"""Celery application: Redis broker, at-least-once delivery, no result backend.

Job state lives in PostgreSQL (``discovery_jobs``), not in Celery results, so the API and
UI never depend on the broker to know what happened.
"""

from celery import Celery
from celery.signals import worker_ready

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("profilefinder", broker=settings.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    timezone="UTC",
    enable_utc=True,
    # At-least-once: a task is acknowledged only after it finishes, and redelivered if the
    # worker dies. Tasks are idempotent (atomic job claim + resumable progress).
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # Redis redelivers unacknowledged tasks after this long; it must exceed the job time limit.
    broker_transport_options={"visibility_timeout": max(3600, settings.discovery_job_time_limit * 2)},
    broker_connection_retry_on_startup=True,
    task_default_queue="default",
    task_routes={"discovery.*": {"queue": "discovery"}},
    task_always_eager=settings.celery_task_always_eager,
    beat_schedule={
        "sweep-discovery-jobs": {"task": "maintenance.sweep_jobs", "schedule": 60.0},
        "sync-integrations": {"task": "maintenance.sync_integrations", "schedule": 3600.0},
    },
)


@worker_ready.connect
def _on_worker_ready(**_: object) -> None:
    celery_app.send_task("maintenance.sync_integrations")
