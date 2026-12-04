import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import ConnectedAccountStatus, Platform


class ConnectStart(BaseModel):
    authorization_url: str


class ConnectedAccountOut(BaseModel):
    """Never includes tokens."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform: Platform
    username: str | None
    display_name: str | None
    profile_url: str | None
    links: list[str]
    scopes: list[str]
    status: ConnectedAccountStatus
    created_at: datetime
    updated_at: datetime
