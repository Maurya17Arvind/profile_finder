"""Consent Agent: a job may only run, and keep running, under an active consent that
covers every platform it touches. Checked before the first step and between every step."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import DiscoveryJob, User
from app.services import consent_service


class ConsentWithdrawn(Exception):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class ConsentAgent:
    def check(self, db: Session, job: DiscoveryJob, user: User) -> None:
        try:
            consent_service.validate_for_discovery(db, user, job.consent_id, list(job.platforms))
        except AppError as exc:
            raise ConsentWithdrawn(exc.message, exc.code) from exc
