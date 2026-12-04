"""Discovery jobs: creation (consent, plan and safety checks), dispatch, inspection,
cancellation, deletion, and the sweeper that keeps the queue healthy."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.agents.discovery_agent import ACCOUNTS_STEP, DiscoveryAgent, active_accounts
from app.agents.orchestrator import add_event
from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.integrations.base import AdapterError
from app.integrations.safe_http import SafeFetcher
from app.models import DiscoveredProfile, DiscoveryJob, User
from app.models.enums import ConfirmationStatus, EventLevel, JobStatus, OwnershipStatus
from app.schemas.discovery import DiscoveryCreate, JobDetail, JobEventOut, JobStep, JobSummary
from app.services import consent_service, dashboard_service
from app.services.audit import record_audit
from app.services.consent_service import ACTIVE_JOB_STATES

logger = logging.getLogger("profilefinder.discovery")


def _now() -> datetime:
    return datetime.now(UTC)


# --------------------------------------------------------------------------- create
def create_job(
    db: Session, user: User, body: DiscoveryCreate, ip: str | None, ua: str | None
) -> tuple[DiscoveryJob, bool]:
    """Validate and create a job. Returns ``(job, created)``; ``created`` is False when an
    earlier request with the same idempotency key already created it."""
    if body.idempotency_key:
        existing = db.scalar(
            select(DiscoveryJob).where(
                DiscoveryJob.user_id == user.id, DiscoveryJob.idempotency_key == body.idempotency_key
            )
        )
        if existing is not None:
            return existing, False

    platforms = [p.value for p in body.platforms]
    consent = consent_service.validate_for_discovery(db, user, body.consent_id, platforms)

    usage = dashboard_service.plan_usage(db, user)
    if len(platforms) > usage.platforms_per_job:
        raise AppError(
            f"Your {usage.plan_name} plan allows {usage.platforms_per_job} platforms per discovery.",
            code="plan_limit_platforms",
            status_code=403,
            details={"limit": usage.platforms_per_job},
        )
    if usage.jobs_used >= usage.jobs_limit:
        raise AppError(
            f"You have used all {usage.jobs_limit} discoveries included in your {usage.plan_name} plan this period.",
            code="plan_limit_jobs",
            status_code=403,
            details={"limit": usage.jobs_limit, "resets_at": usage.resets_at.isoformat()},
        )
    active = db.scalar(
        select(func.count(DiscoveryJob.id)).where(
            DiscoveryJob.user_id == user.id, DiscoveryJob.status.in_(ACTIVE_JOB_STATES)
        )
    )
    if (active or 0) >= get_settings().discovery_max_active_jobs:
        raise ConflictError(
            "You already have discoveries in progress. Wait for one to finish or cancel it.",
            code="too_many_active_jobs",
        )

    if body.website_url:
        try:
            SafeFetcher(user_agent="check").check_url(body.website_url, resolve=False)
        except AdapterError as exc:
            raise AppError(
                exc.message,
                code="validation_error",
                status_code=422,
                details=[{"field": "website_url", "message": exc.message}],
            ) from exc

    job = DiscoveryJob(
        user_id=user.id,
        consent_id=consent.id,
        status=JobStatus.QUEUED,
        subject_name=consent.subject_name or user.full_name,
        usernames=body.usernames,
        website_url=body.website_url,
        platforms=platforms,
        # Connected accounts become the first step when the user has any on these platforms.
        progress={ACCOUNTS_STEP: {"status": "pending"}} if active_accounts(db, user.id, platforms) else {},
        idempotency_key=body.idempotency_key,
    )
    db.add(job)
    db.flush()
    add_event(db, job, "job.created", "Discovery queued.")
    record_audit(
        db,
        "discovery.job_created",
        actor_id=user.id,
        resource_type="discovery_job",
        resource_id=job.id,
        ip=ip,
        user_agent=ua,
        details={"platforms": platforms, "website": bool(body.website_url), "usernames": len(body.usernames)},
    )
    return job, True


def dispatch(db: Session, job: DiscoveryJob) -> bool:
    """Queue the job for a worker. Call only after the job is committed. If the broker is
    unreachable the job stays queued and the sweeper dispatches it later."""
    from app.workers.tasks import run_discovery_job  # local import: keeps Celery out of API import time

    try:
        result = run_discovery_job.apply_async(
            args=[str(job.id)], retry=True, retry_policy={"max_retries": 2, "interval_start": 0, "interval_step": 0.5}
        )
    except Exception:  # noqa: BLE001 — broker down: the sweeper is the backstop
        logger.warning("Could not queue discovery job %s; the sweeper will retry", job.id)
        return False
    if not get_settings().celery_task_always_eager:
        db.execute(
            DiscoveryJob.__table__.update()
            .where(DiscoveryJob.id == job.id, DiscoveryJob.status == JobStatus.QUEUED)
            .values(task_id=result.id, updated_at=_now())
        )
    return True


# --------------------------------------------------------------------------- read
def _get(db: Session, user: User, job_id: uuid.UUID) -> DiscoveryJob:
    job = db.get(DiscoveryJob, job_id)
    if job is None or job.user_id != user.id:
        raise NotFoundError("Discovery not found", code="job_not_found")
    return job


def _profile_counts(db: Session, user: User, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not job_ids:
        return {}
    return dict(
        db.execute(
            select(DiscoveredProfile.job_id, func.count(DiscoveredProfile.id))
            .where(DiscoveredProfile.user_id == user.id, DiscoveredProfile.job_id.in_(job_ids))
            .group_by(DiscoveredProfile.job_id)
        ).all()
    )


def list_jobs(db: Session, user: User, limit: int = 50) -> list[JobSummary]:
    jobs = list(
        db.scalars(
            select(DiscoveryJob)
            .where(DiscoveryJob.user_id == user.id)
            .order_by(DiscoveryJob.created_at.desc())
            .limit(limit)
        )
    )
    counts = _profile_counts(db, user, [j.id for j in jobs])
    return [JobSummary.model_validate(j).model_copy(update={"profiles_found": counts.get(j.id, 0)}) for j in jobs]


def steps_for(job: DiscoveryJob) -> list[JobStep]:
    progress = job.progress or {}
    steps = []
    for key in DiscoveryAgent().plan(job):
        entry = progress.get(key, {})
        steps.append(
            JobStep(
                key=key,
                label=DiscoveryAgent().label_for(key),
                status=entry.get("status", "pending"),
                found=entry.get("found", 0),
                message=entry.get("message"),
                notes=entry.get("notes", []),
            )
        )
    return steps


def job_detail(db: Session, user: User, job_id: uuid.UUID) -> JobDetail:
    job = _get(db, user, job_id)
    count = _profile_counts(db, user, [job.id]).get(job.id, 0)
    return JobDetail(
        **JobSummary.model_validate(job).model_dump(exclude={"profiles_found"}),
        profiles_found=count,
        consent_id=job.consent_id,
        usernames=job.usernames or [],
        error=job.error,
        steps=steps_for(job),
        events=[JobEventOut.model_validate(e) for e in job.events],
    )


def list_profiles(db: Session, user: User, job_id: uuid.UUID) -> list[DiscoveredProfile]:
    job = _get(db, user, job_id)
    return list(
        db.scalars(
            select(DiscoveredProfile)
            .where(DiscoveredProfile.job_id == job.id, DiscoveredProfile.user_id == user.id)
            .options(selectinload(DiscoveredProfile.evidence))
            .order_by(DiscoveredProfile.platform, DiscoveredProfile.created_at)
        )
    )


# --------------------------------------------------------------------------- confirm / reject
DECISIONS = {
    ConfirmationStatus.CONFIRMED: "profile.confirmed",
    ConfirmationStatus.REJECTED: "profile.rejected",
    ConfirmationStatus.PENDING: "profile.decision_undone",
}


def _get_profile(db: Session, user: User, profile_id: uuid.UUID) -> DiscoveredProfile:
    profile = db.get(DiscoveredProfile, profile_id)
    if profile is None or profile.user_id != user.id:
        raise NotFoundError("Profile not found", code="profile_not_found")
    return profile


def decide_profile(
    db: Session,
    user: User,
    profile_id: uuid.UUID,
    decision: ConfirmationStatus,
    ip: str | None,
    ua: str | None,
) -> DiscoveredProfile:
    """Record the user's own decision about a result: it is theirs (confirm), it is not (reject),
    or undo either. Confirming makes the profile ``USER_CONFIRMED``; rejecting or undoing puts
    back the category its evidence earned. Allowed only once the discovery has finished, so a
    running verification step can never overwrite the decision."""
    profile = _get_profile(db, user, profile_id)
    job = db.get(DiscoveryJob, profile.job_id)
    if job is None or job.status in ACTIVE_JOB_STATES:
        raise ConflictError("Wait for the discovery to finish before reviewing its results", code="job_still_running")
    if profile.confirmation_status == decision:
        return profile

    extra = dict(profile.extra or {})
    if profile.ownership_status != OwnershipStatus.USER_CONFIRMED:
        extra["evidence_status"] = profile.ownership_status.value  # what the evidence alone supports
    if decision == ConfirmationStatus.CONFIRMED:
        profile.ownership_status = OwnershipStatus.USER_CONFIRMED
    else:
        profile.ownership_status = OwnershipStatus(extra.get("evidence_status", OwnershipStatus.UNCONFIRMED.value))
    profile.extra = extra
    profile.confirmation_status = decision
    profile.confirmed_at = None if decision == ConfirmationStatus.PENDING else _now()
    record_audit(
        db,
        DECISIONS[decision],
        actor_id=user.id,
        resource_type="discovered_profile",
        resource_id=profile.id,
        ip=ip,
        user_agent=ua,
        details={"platform": profile.platform.value, "job_id": str(job.id)},
    )
    db.flush()
    db.refresh(profile)
    return profile


# --------------------------------------------------------------------------- cancel / delete
def cancel_job(db: Session, user: User, job_id: uuid.UUID, ip: str | None, ua: str | None) -> DiscoveryJob:
    job = _get(db, user, job_id)
    if job.status not in ACTIVE_JOB_STATES:
        raise ConflictError("This discovery has already finished", code="job_not_active")
    consent_service.cancel_job(db, job, "Cancelled by you.")
    record_audit(
        db, "discovery.job_cancelled", actor_id=user.id, resource_type="discovery_job", resource_id=job.id, ip=ip,
        user_agent=ua,
    )  # fmt: skip
    return job


def delete_job(db: Session, user: User, job_id: uuid.UUID, ip: str | None, ua: str | None) -> None:
    from app.services import deletion_service  # local import: avoids a cycle

    job = _get(db, user, job_id)
    if job.status in ACTIVE_JOB_STATES:
        consent_service.cancel_job(db, job, "Deleted by you.")
    profiles = _profile_counts(db, user, [job.id]).get(job.id, 0)
    keys = deletion_service.delete_job_data(db, job)
    record_audit(
        db,
        "discovery.job_deleted",
        actor_id=user.id,
        resource_type="discovery_job",
        resource_id=job_id,
        ip=ip,
        user_agent=ua,
        details={"profiles_deleted": profiles},
    )
    db.flush()
    deletion_service.delete_quietly(keys)


# --------------------------------------------------------------------------- sweeper
def sweep(db: Session) -> dict:
    """System task. Re-dispatches queued jobs that no worker picked up and fails running
    jobs whose worker disappeared (beyond the hard time limit plus the longest retry wait)."""
    settings = get_settings()
    now = _now()
    requeue_before = now - timedelta(seconds=settings.discovery_requeue_after_seconds)
    stale_before = now - timedelta(seconds=settings.discovery_job_time_limit + 600)

    requeued = 0
    for job in db.scalars(
        select(DiscoveryJob).where(DiscoveryJob.status == JobStatus.QUEUED, DiscoveryJob.updated_at < requeue_before)
    ):
        job.updated_at = now
        db.flush()
        db.commit()
        if dispatch(db, job):
            requeued += 1
        db.commit()

    failed = 0
    for job in db.scalars(
        select(DiscoveryJob).where(DiscoveryJob.status == JobStatus.RUNNING, DiscoveryJob.updated_at < stale_before)
    ):
        job.status = JobStatus.FAILED
        job.error = "The job stopped responding and was ended."
        job.completed_at = now
        add_event(db, job, "job.failed", "Discovery stopped responding and was ended.", EventLevel.ERROR)
        failed += 1
    db.commit()
    return {"requeued": requeued, "failed_stale": failed}
