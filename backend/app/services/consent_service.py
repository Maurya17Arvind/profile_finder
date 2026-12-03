"""Consent ledger: grant, inspect, validate and revoke discovery consent.

The ledger is append-only. A grant is *active* when it is a ``discovery``/``granted``
record that has not expired and has no ``revoked`` record pointing at it.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.models import ConsentRecord, DiscoveryJob, JobEvent, User
from app.models.enums import (
    ConsentAction,
    ConsentType,
    DeletionScope,
    EventLevel,
    JobStatus,
    SubjectRelationship,
)
from app.schemas.consent import ConsentDraft, ConsentGrantRequest
from app.services.audit import record_audit

logger = logging.getLogger("profilefinder.consent")

ACTIVE_JOB_STATES = (JobStatus.QUEUED, JobStatus.RUNNING)


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def build_statement(req: ConsentDraft, policy_version: str) -> str:
    platforms = ", ".join(p.value for p in req.scope.platforms)
    if req.subject_relationship == SubjectRelationship.SELF:
        who = f"I, {req.subject_name}, am the person whose profiles will be discovered"
    else:
        who = (
            f"I have been explicitly authorised by {req.subject_name} to discover their profiles "
            f"(authorisation: {req.authorization_reference.strip()})"
        )
    photo = (
        "I allow an optional photograph to be used for upload validation and non-identifying visual analysis only"
        if req.scope.allow_photo_analysis
        else "No photograph analysis is permitted"
    )
    return (
        f"{who}. I consent to ProfileFinder AI searching only platform-approved sources and identifiers I provide "
        f"on: {platforms}. {photo}. Photographs are never used for facial recognition or identity matching. "
        f"I will use the results lawfully. I can revoke this consent at any time. Policy version {policy_version}."
    )


def grant_discovery_consent(
    db: Session, user: User, req: ConsentGrantRequest, ip: str | None, ua: str | None
) -> ConsentRecord:
    settings = get_settings()
    record = ConsentRecord(
        user_id=user.id,
        consent_type=ConsentType.DISCOVERY,
        action=ConsentAction.GRANTED,
        policy_version=settings.consent_policy_version,
        subject_relationship=req.subject_relationship,
        subject_name=req.subject_name,
        scope={
            "platforms": [p.value for p in req.scope.platforms],
            "allow_photo_analysis": req.scope.allow_photo_analysis,
            "authorization_reference": req.authorization_reference,
        },
        statement=build_statement(req, settings.consent_policy_version),
        ip_address=ip,
        user_agent=(ua or "")[:500] or None,
        expires_at=_now() + timedelta(days=req.expires_in_days),
    )
    db.add(record)
    db.flush()
    record_audit(
        db,
        "consent.granted",
        actor_id=user.id,
        resource_type="consent_record",
        resource_id=record.id,
        ip=ip,
        user_agent=ua,
        details={"platforms": record.scope["platforms"], "relationship": req.subject_relationship.value},
    )
    return record


def history(db: Session, user: User) -> list[ConsentRecord]:
    return list(
        db.scalars(
            select(ConsentRecord).where(ConsentRecord.user_id == user.id).order_by(ConsentRecord.created_at.desc())
        )
    )


def _revoked_ids(records: list[ConsentRecord]) -> set[uuid.UUID]:
    return {r.revokes_id for r in records if r.action == ConsentAction.REVOKED and r.revokes_id}


def active_discovery_consents(db: Session, user: User) -> list[ConsentRecord]:
    records = history(db, user)
    revoked = _revoked_ids(records)
    now = _now()
    return [
        r
        for r in records
        if r.consent_type == ConsentType.DISCOVERY
        and r.action == ConsentAction.GRANTED
        and r.id not in revoked
        and (r.expires_at is None or _aware(r.expires_at) > now)
    ]


def validate_for_discovery(db: Session, user: User, consent_id: uuid.UUID, platforms: list[str]) -> ConsentRecord:
    """Raise unless ``consent_id`` is an active discovery consent of ``user`` whose scope
    covers every requested platform. Used by the API and by the Consent Agent before
    and during every job."""
    record = db.get(ConsentRecord, consent_id)
    if record is None or record.user_id != user.id or record.consent_type != ConsentType.DISCOVERY:
        raise NotFoundError("Consent record not found", code="consent_not_found")
    if record.action != ConsentAction.GRANTED:
        raise ForbiddenError("This is not a consent grant", code="consent_invalid")
    revoked = db.scalar(
        select(ConsentRecord.id).where(
            ConsentRecord.revokes_id == record.id, ConsentRecord.action == ConsentAction.REVOKED
        )
    )
    if revoked is not None:
        raise ForbiddenError("This consent has been revoked", code="consent_revoked")
    if record.expires_at is not None and _aware(record.expires_at) <= _now():
        raise ForbiddenError("This consent has expired. Please grant consent again.", code="consent_expired")
    allowed = set(record.scope.get("platforms", []))
    outside = sorted(set(platforms) - allowed)
    if outside:
        raise ForbiddenError(
            "Requested platforms are outside the consented scope",
            code="consent_scope_exceeded",
            details={"platforms": outside},
        )
    return record


def revoke(
    db: Session,
    user: User,
    *,
    consent_id: uuid.UUID | None,
    delete_data: bool,
    reason: str | None,
    ip: str | None,
    ua: str | None,
) -> tuple[list[uuid.UUID], list[uuid.UUID], uuid.UUID | None]:
    """Revoke one or all active discovery consents, cancel their outstanding jobs and,
    optionally, delete the data gathered under them."""
    from app.services import deletion_service  # local import: avoids a cycle

    active = active_discovery_consents(db, user)
    if consent_id is not None:
        targets = [c for c in active if c.id == consent_id]
        if not targets:
            raise AppError("No active consent with that id", code="consent_not_active", status_code=404)
    else:
        targets = active
    if not targets:
        raise AppError("You have no active discovery consent to revoke", code="consent_not_active", status_code=404)

    settings = get_settings()
    for target in targets:
        db.add(
            ConsentRecord(
                user_id=user.id,
                consent_type=ConsentType.DISCOVERY,
                action=ConsentAction.REVOKED,
                revokes_id=target.id,
                policy_version=settings.consent_policy_version,
                subject_relationship=target.subject_relationship,
                subject_name=target.subject_name,
                scope=target.scope,
                statement=f"Consent {target.id} revoked by the user." + (f" Reason: {reason}" if reason else ""),
                ip_address=ip,
                user_agent=(ua or "")[:500] or None,
            )
        )
    target_ids = [t.id for t in targets]
    cancelled = cancel_jobs_for_consents(db, user.id, target_ids, "Consent was revoked")
    record_audit(
        db,
        "consent.revoked",
        actor_id=user.id,
        resource_type="consent_record",
        resource_id=",".join(str(i) for i in target_ids)[:64],
        ip=ip,
        user_agent=ua,
        details={"consent_ids": [str(i) for i in target_ids], "cancelled_jobs": len(cancelled)},
    )

    deletion_id = None
    if delete_data:
        request = deletion_service.create_request(
            db, user, DeletionScope.DISCOVERY_DATA, reason=reason, details={"consent_ids": [str(i) for i in target_ids]}
        )
        deletion_service.process_request(db, request)
        deletion_id = request.id
    db.flush()
    return target_ids, cancelled, deletion_id


def cancel_jobs_for_consents(
    db: Session, user_id: uuid.UUID, consent_ids: list[uuid.UUID], message: str
) -> list[uuid.UUID]:
    jobs = list(
        db.scalars(
            select(DiscoveryJob).where(
                DiscoveryJob.user_id == user_id,
                DiscoveryJob.consent_id.in_(consent_ids),
                DiscoveryJob.status.in_(ACTIVE_JOB_STATES),
            )
        )
    )
    for job in jobs:
        cancel_job(db, job, message)
    return [j.id for j in jobs]


def cancel_job(db: Session, job: DiscoveryJob, message: str) -> None:
    """Mark an active job cancelled and ask Celery to drop its task. A running worker
    notices the new status at its next checkpoint and stops."""
    job.status = JobStatus.CANCELLED
    job.cancelled_at = _now()
    db.add(
        JobEvent(
            job_id=job.id,
            user_id=job.user_id,
            event_type="job.cancelled",
            level=EventLevel.WARNING,
            message=f"Discovery stopped: {message}",
        )
    )
    if job.task_id:
        _revoke_task(job.task_id)


def _revoke_task(task_id: str) -> None:
    """Ask Celery to drop a queued/running task. Workers also re-check consent between
    steps, so a missed revoke still stops the job at the next checkpoint."""
    try:
        from app.workers.celery_app import celery_app

        celery_app.control.revoke(task_id, terminate=False)
    except Exception:  # noqa: BLE001 — broker may be unavailable; worker checkpoint is the backstop
        logger.warning("Could not revoke task %s; the worker consent checkpoint will stop it", task_id)
