"""Central orchestrator: runs one discovery job through the agents.

    claim → Consent → [Discovery → Platform Integration → Cross-Link] per step → Verification → finish

Guarantees:

* **Runs once.** The job is claimed atomically (``queued`` → ``running`` with this task id),
  so a duplicate or re-dispatched task is a no-op. A Celery retry or a redelivery after a
  worker crash keeps the same task id and re-claims the job.
* **Resumable / idempotent.** Each step's outcome is saved as it finishes; a retry skips the
  steps that are already done, and the Cross-Link Agent never duplicates profiles.
* **Stops on withdrawal.** Before every step the job status and the consent are re-checked;
  a cancelled job or revoked/expired consent stops the run immediately.
* **Least privilege.** The system context is used only to claim the job; everything after
  that runs scoped to the job owner's tenant (PostgreSQL RLS).
* **No fabrication.** Only what an adapter actually returned is stored.

The Report Agent (PDF reports and notifications) is added in Phase 5.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.agents.consent_agent import ConsentAgent, ConsentWithdrawn
from app.agents.crosslink_agent import CrossLinkAgent
from app.agents.discovery_agent import DiscoveryAgent
from app.agents.platform_agent import COMPLETED, FAILED, RETRYING, UNAVAILABLE, PlatformIntegrationAgent
from app.agents.verification_agent import VerificationAgent
from app.core.config import get_settings
from app.core.database import SessionLocal, set_system_context, set_tenant
from app.models import DiscoveryJob, JobEvent, User
from app.models.enums import EventLevel, JobStatus
from app.services import integration_service

logger = logging.getLogger("profilefinder.orchestrator")

DONE_STEP_STATES = {COMPLETED, UNAVAILABLE, FAILED}


class RetryLater(Exception):  # noqa: N818 — a control-flow signal, not an error
    def __init__(self, countdown: float | None) -> None:
        super().__init__("retry later")
        self.countdown = countdown


def _now() -> datetime:
    return datetime.now(UTC)


def add_event(
    db: Session, job: DiscoveryJob, event_type: str, message: str, level: EventLevel = EventLevel.INFO, **details
) -> None:
    db.add(
        JobEvent(
            job_id=job.id, user_id=job.user_id, event_type=event_type, level=level, message=message, details=details
        )
    )


class Orchestrator:
    def __init__(self, fetcher_factory=None, session_factory=None, sleep=None) -> None:
        # Resolved at call time so tests (and future configuration) can substitute them.
        self.fetcher_factory = fetcher_factory or (lambda settings: integration_service.make_fetcher(settings))
        self.session_factory = session_factory or (lambda: SessionLocal())
        self.sleep = sleep
        self.consent = ConsentAgent()
        self.discovery = DiscoveryAgent()
        self.crosslink = CrossLinkAgent()
        self.verification = VerificationAgent()

    # ------------------------------------------------------------------ entry point
    def run(self, job_id: uuid.UUID, *, task_id: str, final_attempt: bool = False) -> None:
        db = self.session_factory()
        try:
            job = self._claim(db, job_id, task_id)
            if job is None:
                return
            try:
                self._execute(db, job, final_attempt)
            except (RetryLater, SoftTimeLimitExceeded):
                raise
            except Exception:
                logger.exception("Discovery job %s crashed", job_id)
                db.rollback()
                self._finish(db, job, forced=JobStatus.FAILED, error="An unexpected error stopped this job.")
        except SoftTimeLimitExceeded:
            db.rollback()
            self._timed_out(db, job_id)
        finally:
            db.close()

    # ------------------------------------------------------------------ claim
    def _claim(self, db: Session, job_id: uuid.UUID, task_id: str) -> DiscoveryJob | None:
        set_system_context(db, True)
        previous = db.scalar(select(DiscoveryJob.status).where(DiscoveryJob.id == job_id))
        now = _now()
        claimed = db.execute(
            update(DiscoveryJob)
            .where(
                DiscoveryJob.id == job_id,
                or_(
                    DiscoveryJob.status == JobStatus.QUEUED,
                    and_(DiscoveryJob.status == JobStatus.RUNNING, DiscoveryJob.task_id == task_id),
                ),
            )
            .values(
                status=JobStatus.RUNNING,
                task_id=task_id,
                started_at=func.coalesce(DiscoveryJob.started_at, now),
                updated_at=now,
            )
            .execution_options(synchronize_session=False)
        ).rowcount
        if not claimed:
            db.rollback()
            logger.info("Job %s not claimed by task %s (status %s)", job_id, task_id, previous)
            return None
        user_id = db.scalar(select(DiscoveryJob.user_id).where(DiscoveryJob.id == job_id))
        db.commit()

        # From here on, act only as the job owner.
        set_system_context(db, False)
        set_tenant(db, user_id)
        job = db.get(DiscoveryJob, job_id)
        if previous == JobStatus.QUEUED:
            add_event(db, job, "job.started", "Discovery started.")
        else:
            add_event(db, job, "job.resumed", "Discovery resumed after a pause.")
        db.commit()
        return job

    # ------------------------------------------------------------------ main loop
    def _checkpoint(self, db: Session, job: DiscoveryJob, user: User) -> bool:
        db.refresh(job)
        if job.status != JobStatus.RUNNING:
            return False
        try:
            self.consent.check(db, job, user)
        except ConsentWithdrawn as exc:
            self._finish(db, job, forced=JobStatus.CANCELLED, error=exc.message)
            return False
        return True

    def _execute(self, db: Session, job: DiscoveryJob, final_attempt: bool) -> None:
        settings = get_settings()
        user = db.get(User, job.user_id)
        if not self._checkpoint(db, job, user):
            return
        steps = self.discovery.plan(job)
        request = self.discovery.request_for(db, job)
        retry_after: list[float | None] = []

        kwargs = {"sleep": self.sleep} if self.sleep else {}
        with self.fetcher_factory(settings) as fetcher:
            agent = PlatformIntegrationAgent(fetcher, settings, **kwargs)
            for step in steps:
                if (job.progress or {}).get(step, {}).get("status") in DONE_STEP_STATES:
                    continue
                if not self._checkpoint(db, job, user):
                    return
                adapter = self.discovery.adapter_for(step)
                outcome = agent.run(adapter, request)
                if outcome.status == RETRYING and final_attempt:
                    outcome.status = FAILED
                new = self.crosslink.merge(db, job, outcome.result.profiles) if outcome.status == COMPLETED else 0
                self._record_step(db, job, step, adapter.display_name, outcome, new)
                db.commit()
                if outcome.status == RETRYING:
                    retry_after.append(outcome.retry_after)

        if retry_after:
            known = [r for r in retry_after if r is not None]
            raise RetryLater(max(known) if known else None)

        if not self._checkpoint(db, job, user):
            return
        links = self.crosslink.analyze(db, job)
        if links:
            parts = []
            if links.get("reciprocal_link"):
                parts.append(f"{links['reciprocal_link']} reciprocal link(s) with your website")
            if links.get("backlink_to_website"):
                parts.append(f"{links['backlink_to_website']} one-way link(s) back to your website")
            add_event(db, job, "crosslink.completed", "Cross-links found: " + ", ".join(parts) + ".", **links)
        counts = self.verification.classify(db, job)
        if counts:
            summary = ", ".join(f"{n} {status.replace('_', ' ').lower()}" for status, n in sorted(counts.items()))
            add_event(db, job, "verification.completed", f"Evidence evaluated: {summary}.", **counts)
        db.commit()
        self._finish(db, job)

    def _record_step(self, db: Session, job: DiscoveryJob, step: str, label: str, outcome, new: int) -> None:
        found = len(outcome.result.profiles)
        entry = {"status": outcome.status, "found": found, "updated_at": _now().isoformat()}
        if outcome.message:
            entry["message"] = outcome.message
        if outcome.result.notes:
            entry["notes"] = outcome.result.notes
        previous = (job.progress or {}).get(step, {})
        entry["attempts"] = previous.get("attempts", 0) + 1
        job.progress = {**(job.progress or {}), step: entry}

        if outcome.status == COMPLETED:
            noun = "profile link" if found == 1 else "profile links"
            add_event(db, job, f"step.{COMPLETED}", f"{label}: found {found} {noun}.", step=step, found=found, new=new)
            for note in outcome.result.notes:
                add_event(db, job, "step.note", f"{label}: {note}", step=step)
        elif outcome.status == UNAVAILABLE:
            add_event(db, job, f"step.{UNAVAILABLE}", f"{label}: not available. {outcome.message}", step=step)
        elif outcome.status == FAILED:
            add_event(db, job, f"step.{FAILED}", f"{label}: {outcome.message}", EventLevel.ERROR, step=step)
        else:
            add_event(
                db, job, f"step.{RETRYING}", f"{label}: {outcome.message}. Will retry.", EventLevel.WARNING, step=step
            )

    # ------------------------------------------------------------------ finish
    def _finish(
        self, db: Session, job: DiscoveryJob, *, forced: JobStatus | None = None, error: str | None = None
    ) -> None:
        db.refresh(job, with_for_update=True)
        if job.status != JobStatus.RUNNING:
            db.commit()  # already cancelled (or finished) elsewhere: leave it as it is
            return
        now = _now()
        if forced is None:
            states = [entry.get("status") for entry in (job.progress or {}).values()]
            failed = [s for s in states if s == FAILED]
            if not failed:
                forced = JobStatus.COMPLETED
            elif COMPLETED in states:
                forced = JobStatus.PARTIALLY_COMPLETED
            else:
                forced = JobStatus.FAILED
                error = error or "No source could be checked."
        job.status = forced
        job.error = error
        if forced == JobStatus.CANCELLED:
            job.cancelled_at = now
            add_event(db, job, "job.cancelled", f"Discovery stopped: {error}", EventLevel.WARNING)
        else:
            job.completed_at = now
            level = EventLevel.ERROR if forced == JobStatus.FAILED else EventLevel.INFO
            message = {
                JobStatus.COMPLETED: "Discovery finished.",
                JobStatus.PARTIALLY_COMPLETED: "Discovery finished, but some sources could not be checked.",
                JobStatus.FAILED: f"Discovery failed. {error or ''}".strip(),
            }[forced]
            add_event(db, job, f"job.{forced.value}", message, level)
        db.commit()

    def _timed_out(self, db: Session, job_id: uuid.UUID) -> None:
        set_system_context(db, True)
        job = db.get(DiscoveryJob, job_id)
        if job is None:
            return
        set_system_context(db, False)
        set_tenant(db, job.user_id)
        progress = dict(job.progress or {})
        for step in self.discovery.plan(job):
            if progress.get(step, {}).get("status") not in DONE_STEP_STATES:
                progress[step] = {**progress.get(step, {}), "status": FAILED, "message": "Timed out"}
        job.progress = progress
        db.commit()
        self._finish(db, job, error="The job took too long and was stopped.")
