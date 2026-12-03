"""Secure deletion workflows (DPDP Act 2023 right to erasure).

Scopes
------
* ``discovery_data``    — discovery jobs (optionally only those under given consents) with
                           their profiles, evidence, events, reports, report files and uploads.
* ``all_personal_data`` — the above for every job, plus connected accounts (OAuth tokens)
                           and uploads. The account itself remains usable (you stay signed in).
* ``account``           — everything above, then the account is anonymised and disabled.

The consent ledger is retained as proof of lawful processing, but on account deletion its
personal fields (subject name, statement, IP, user-agent) are redacted.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import (
    ConnectedAccount,
    ConsentRecord,
    DeletionRequest,
    DiscoveryJob,
    Report,
    Upload,
    User,
    UserSession,
)
from app.models.enums import DeletionScope, DeletionStatus, UploadStatus, UserStatus
from app.services.audit import record_audit
from app.services.storage import delete_quietly


def _now() -> datetime:
    return datetime.now(UTC)


def create_request(
    db: Session, user: User, scope: DeletionScope, *, reason: str | None = None, details: dict | None = None
) -> DeletionRequest:
    req = DeletionRequest(user_id=user.id, scope=scope, reason=reason, details=details or {})
    db.add(req)
    db.flush()
    record_audit(
        db,
        "privacy.deletion_requested",
        actor_id=user.id,
        resource_type="deletion_request",
        resource_id=req.id,
        details={"scope": scope.value},
    )
    return req


def _delete_jobs(db: Session, user_id: uuid.UUID, consent_ids: list[uuid.UUID] | None) -> tuple[int, list[str]]:
    q = select(DiscoveryJob).where(DiscoveryJob.user_id == user_id)
    if consent_ids is not None:
        q = q.where(DiscoveryJob.consent_id.in_(consent_ids))
    jobs = list(db.scalars(q))
    keys: list[str] = []
    for job in jobs:
        keys += delete_job_data(db, job)
    return len(jobs), keys


def delete_job_data(db: Session, job: DiscoveryJob) -> list[str]:
    """Delete one job with its reports, upload, profiles, evidence and events. Returns the
    storage keys of files to remove once the transaction is safe to commit."""
    keys: list[str] = []
    for report in db.scalars(select(Report).where(Report.job_id == job.id)):
        if report.storage_key:
            keys.append(report.storage_key)
        db.delete(report)
    if job.upload_id:
        upload = db.get(Upload, job.upload_id)
        if upload is not None:
            keys.append(upload.storage_key)
            db.delete(upload)
    db.delete(job)  # ORM cascade removes profiles, evidence and events
    db.flush()
    return keys


def _delete_uploads(db: Session, user_id: uuid.UUID) -> list[str]:
    keys = []
    for upload in db.scalars(select(Upload).where(Upload.user_id == user_id)):
        keys.append(upload.storage_key)
        upload.status = UploadStatus.DELETED
        db.delete(upload)
    return keys


def _allow_ledger_purge(db: Session) -> None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT set_config('app.allow_ledger_purge', 'on', true)"))


def process_request(db: Session, req: DeletionRequest) -> DeletionRequest:
    user = db.get(User, req.user_id)
    req.status = DeletionStatus.PROCESSING
    summary: dict = {}
    try:
        consent_ids = None
        if req.scope == DeletionScope.DISCOVERY_DATA and req.details.get("consent_ids"):
            consent_ids = [uuid.UUID(c) for c in req.details["consent_ids"]]
        jobs_deleted, keys = _delete_jobs(db, user.id, consent_ids)
        summary["jobs_deleted"] = jobs_deleted

        if req.scope in (DeletionScope.ALL_PERSONAL_DATA, DeletionScope.ACCOUNT):
            keys += _delete_uploads(db, user.id)
            accounts = list(db.scalars(select(ConnectedAccount).where(ConnectedAccount.user_id == user.id)))
            for acc in accounts:
                db.delete(acc)
            summary["connected_accounts_deleted"] = len(accounts)

        if req.scope == DeletionScope.ACCOUNT:
            for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id)):
                db.delete(s)
            _allow_ledger_purge(db)
            for rec in db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == user.id)):
                rec.subject_name = None
                rec.statement = "[redacted after account deletion]"
                rec.ip_address = None
                rec.user_agent = None
                rec.scope = {k: v for k, v in rec.scope.items() if k == "platforms"}
            user.email = f"deleted-{user.id}@deleted.invalid"
            user.full_name = "Deleted user"
            user.password_hash = "!"  # noqa: S105 — unusable: never a valid argon2 hash
            user.mfa_enabled = False
            user.mfa_secret_encrypted = None
            user.status = UserStatus.DELETED
            user.deleted_at = _now()
            user.token_version += 1

        db.flush()
        failed = delete_quietly(keys)
        summary["files_deleted"] = len(keys) - len(failed)
        if failed:
            summary["failed_storage_keys"] = failed
        req.status = DeletionStatus.COMPLETED if not failed else DeletionStatus.FAILED
    except Exception as exc:
        summary["error"] = type(exc).__name__
        req.status = DeletionStatus.FAILED
        raise
    finally:
        req.processed_at = _now()
        req.details = {**req.details, **summary}
        record_audit(
            db,
            "privacy.deletion_processed",
            actor_id=req.user_id,
            resource_type="deletion_request",
            resource_id=req.id,
            details={"scope": req.scope.value, "status": req.status.value, **summary},
        )
    return req
