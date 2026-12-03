import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ClientInfo, client_info, get_current_user, require_verified_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models import DeletionRequest, User
from app.models.enums import DeletionScope, DeletionStatus
from app.schemas.consent import (
    ActiveConsentOut,
    ConsentDraft,
    ConsentGrantRequest,
    ConsentOverview,
    ConsentPreview,
    ConsentRecordOut,
    ConsentRevokeRequest,
    RevokeResult,
)
from app.security.passwords import verify_password
from app.services import consent_service, deletion_service

consent_router = APIRouter(prefix="/consent", tags=["consent"])
privacy_router = APIRouter(prefix="/privacy", tags=["privacy"])


@consent_router.post("", status_code=status.HTTP_201_CREATED, response_model=ConsentRecordOut)
def grant_consent(
    body: ConsentGrantRequest,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    return consent_service.grant_discovery_consent(db, user, body, info.ip, info.user_agent)


@consent_router.post("/preview", response_model=ConsentPreview)
def preview_consent(body: ConsentDraft, user: User = Depends(get_current_user)):
    """The exact statement that granting this draft would record. Nothing is stored."""
    version = get_settings().consent_policy_version
    return ConsentPreview(
        statement=consent_service.build_statement(body, version),
        policy_version=version,
        expires_at=datetime.now(UTC) + timedelta(days=body.expires_in_days),
    )


@consent_router.get("", response_model=ConsentOverview)
def list_consent(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ConsentOverview(
        active=[ActiveConsentOut.model_validate(r) for r in consent_service.active_discovery_consents(db, user)],
        history=[ConsentRecordOut.model_validate(r) for r in consent_service.history(db, user)],
        policy_version=get_settings().consent_policy_version,
    )


@privacy_router.post("/revoke", response_model=RevokeResult)
def revoke_consent(
    body: ConsentRevokeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    revoked, cancelled, deletion_id = consent_service.revoke(
        db,
        user,
        consent_id=body.consent_id,
        delete_data=body.delete_data,
        reason=body.reason,
        ip=info.ip,
        ua=info.user_agent,
    )
    return RevokeResult(revoked_consent_ids=revoked, cancelled_job_ids=cancelled, deletion_request_id=deletion_id)


class DeletionRequestIn(BaseModel):
    scope: DeletionScope
    reason: str | None = Field(default=None, max_length=1000)
    password: str | None = Field(default=None, description="Required when scope is 'account'")


class DeletionRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scope: DeletionScope
    status: DeletionStatus
    reason: str | None
    created_at: datetime
    processed_at: datetime | None
    details: dict


@privacy_router.post("/deletion-requests", status_code=status.HTTP_201_CREATED, response_model=DeletionRequestOut)
def request_deletion(
    body: DeletionRequestIn,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.scope == DeletionScope.ACCOUNT and not verify_password(body.password or "", user.password_hash):
        raise AppError("Enter your current password to delete your account", code="invalid_password")
    # Revoking consent first guarantees no job keeps running against deleted data.
    active = consent_service.active_discovery_consents(db, user)
    if active:
        consent_service.revoke(
            db, user, consent_id=None, delete_data=False, reason="Data deletion requested", ip=None, ua=None
        )
    req = deletion_service.create_request(db, user, body.scope, reason=body.reason)
    deletion_service.process_request(db, req)
    if body.scope == DeletionScope.ACCOUNT:
        response.delete_cookie(get_settings().refresh_cookie_name, path="/api/v1/auth")
    return req


@privacy_router.get("/deletion-requests", response_model=list[DeletionRequestOut])
def list_deletion_requests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(DeletionRequest)
            .where(DeletionRequest.user_id == user.id)
            .order_by(DeletionRequest.created_at.desc())
        )
    )
