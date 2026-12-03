from fastapi import APIRouter

from app.schemas.integration import IntegrationOut
from app.services import integration_service

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("", response_model=list[IntegrationOut])
def list_integrations():
    """The real status of every platform adapter. Public: contains no secrets or user data."""
    return integration_service.list_integrations()
