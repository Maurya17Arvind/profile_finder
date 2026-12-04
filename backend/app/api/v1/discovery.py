import uuid

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy.orm import Session

from app.api.deps import ClientInfo, client_info, get_current_user, require_verified_user
from app.core.database import get_db
from app.core.rate_limit import enforce
from app.models import User
from app.models.enums import ConfirmationStatus
from app.schemas.auth import MessageResponse
from app.schemas.discovery import DiscoveryCreate, JobDetail, JobSummary, ProfileOut
from app.services import discovery_service

discovery_router = APIRouter(prefix="/discovery", tags=["discovery"])
profiles_router = APIRouter(prefix="/profiles", tags=["profiles"])


@discovery_router.post("", status_code=status.HTTP_202_ACCEPTED, response_model=JobDetail)
def create_discovery(
    body: DiscoveryCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, max_length=100),
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Queue a discovery under an active consent. Send the same ``Idempotency-Key`` (header
    or body) to safely retry a request without creating a second job."""
    enforce(f"discovery:create:{user.id}", 10)
    if idempotency_key and not body.idempotency_key:
        body = body.model_copy(update={"idempotency_key": idempotency_key})
    job, created = discovery_service.create_job(db, user, body, info.ip, info.user_agent)
    if created:
        db.commit()  # a worker must be able to see the job before it is queued
        discovery_service.dispatch(db, job)
        db.commit()
    else:
        response.status_code = status.HTTP_200_OK
    db.expire_all()
    return discovery_service.job_detail(db, user, job.id)


@discovery_router.get("", response_model=list[JobSummary])
def list_discoveries(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return discovery_service.list_jobs(db, user)


@discovery_router.get("/{job_id}", response_model=JobDetail)
def get_discovery(job_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return discovery_service.job_detail(db, user, job_id)


@discovery_router.post("/{job_id}/cancel", response_model=JobDetail)
def cancel_discovery(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Stop a queued or running discovery. Profiles found so far are kept."""
    discovery_service.cancel_job(db, user, job_id, info.ip, info.user_agent)
    db.flush()
    return discovery_service.job_detail(db, user, job_id)


@discovery_router.delete("/{job_id}", response_model=MessageResponse)
def delete_discovery(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Delete a discovery and everything it found (stopping it first if it is running)."""
    discovery_service.delete_job(db, user, job_id, info.ip, info.user_agent)
    return MessageResponse(message="The discovery and its results have been deleted.")


@profiles_router.get("/{job_id}", response_model=list[ProfileOut])
def list_profiles(job_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return discovery_service.list_profiles(db, user, job_id)


def _decide(profile_id: uuid.UUID, decision: ConfirmationStatus, user: User, db: Session, info: ClientInfo):
    enforce(f"profiles:decide:{user.id}", 120)
    return discovery_service.decide_profile(db, user, profile_id, decision, info.ip, info.user_agent)


@profiles_router.post("/{profile_id}/confirm", response_model=ProfileOut)
def confirm_profile(
    profile_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Confirm that a result is your own account. It becomes ``USER_CONFIRMED``."""
    return _decide(profile_id, ConfirmationStatus.CONFIRMED, user, db, info)


@profiles_router.post("/{profile_id}/reject", response_model=ProfileOut)
def reject_profile(
    profile_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Mark a result as not yours. It is kept (marked rejected) so the decision can be undone."""
    return _decide(profile_id, ConfirmationStatus.REJECTED, user, db, info)


@profiles_router.post("/{profile_id}/undo", response_model=ProfileOut)
def undo_profile_decision(
    profile_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Undo a confirmation or rejection: the result goes back to the category its evidence earned."""
    return _decide(profile_id, ConfirmationStatus.PENDING, user, db, info)
