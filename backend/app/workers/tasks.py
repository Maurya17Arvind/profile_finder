"""Celery tasks. Thin wrappers: the work lives in the orchestrator and services."""

from __future__ import annotations

import logging
import uuid

from app.agents.orchestrator import Orchestrator, RetryLater
from app.core.config import get_settings
from app.core.database import system_session
from app.services import discovery_service, integration_service
from app.workers.celery_app import celery_app

logger = logging.getLogger("profilefinder.tasks")
settings = get_settings()

MAX_RETRIES = 3


@celery_app.task(
    bind=True,
    name="discovery.run_job",
    max_retries=MAX_RETRIES,
    soft_time_limit=settings.discovery_job_soft_time_limit,
    time_limit=settings.discovery_job_time_limit,
)
def run_discovery_job(self, job_id: str) -> None:
    final_attempt = self.request.retries >= MAX_RETRIES
    try:
        Orchestrator().run(uuid.UUID(job_id), task_id=self.request.id, final_attempt=final_attempt)
    except RetryLater as exc:
        # Exponential backoff with an upper bound; Celery keeps the same task id, so the
        # retry re-claims the job and resumes from its saved per-platform progress.
        countdown = min(exc.countdown or 30 * (2**self.request.retries), 300)
        logger.info("Job %s will retry in %ss (attempt %s)", job_id, countdown, self.request.retries + 1)
        raise self.retry(countdown=countdown) from exc


@celery_app.task(name="maintenance.sweep_jobs")
def sweep_jobs() -> dict:
    """Re-dispatch queued jobs no worker picked up and fail jobs whose worker vanished."""
    with system_session() as db:
        return discovery_service.sweep(db)


@celery_app.task(name="maintenance.sync_integrations")
def sync_integrations() -> int:
    with system_session() as db:
        return integration_service.sync_integrations(db)
