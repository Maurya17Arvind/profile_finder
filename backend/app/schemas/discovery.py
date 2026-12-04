import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ConfirmationStatus, EventLevel, JobStatus, OwnershipStatus, Platform

_USERNAME = re.compile(r"^@?[A-Za-z0-9._\-]{1,100}$")


class DiscoveryCreate(BaseModel):
    consent_id: uuid.UUID
    platforms: list[Platform] = Field(min_length=1)
    usernames: list[str] = Field(default_factory=list, max_length=10)
    website_url: str | None = Field(default=None, max_length=2048)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=100)

    @field_validator("platforms")
    @classmethod
    def _platforms(cls, v: list[Platform]) -> list[Platform]:
        if Platform.WEBSITE in v:
            raise ValueError("Add your website as website_url, not as a platform")
        return sorted(set(v), key=lambda p: p.value)

    @field_validator("usernames")
    @classmethod
    def _usernames(cls, v: list[str]) -> list[str]:
        seen: dict[str, str] = {}
        for raw in v:
            name = raw.strip()
            if not name:
                continue
            if not _USERNAME.match(name):
                raise ValueError(f"'{name[:40]}' is not a valid username (letters, digits, . _ - and an optional @)")
            seen.setdefault(name.lstrip("@").lower(), name)
        return list(seen.values())

    @field_validator("website_url")
    @classmethod
    def _website(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        v = v.strip()
        if "://" not in v:
            v = "https://" + v
        return v


class JobEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    level: EventLevel
    message: str
    created_at: datetime


class JobStep(BaseModel):
    key: str
    label: str
    status: str  # pending | completed | unavailable | failed | retrying
    found: int = 0
    message: str | None = None
    notes: list[str] = []


class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: JobStatus
    subject_name: str
    platforms: list[Platform]
    website_url: str | None
    profiles_found: int = 0
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None


class JobDetail(JobSummary):
    consent_id: uuid.UUID
    usernames: list[str]
    error: str | None
    steps: list[JobStep]
    events: list[JobEventOut]


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evidence_type: str
    source_url: str | None
    description: str
    created_at: datetime


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform: Platform
    username: str | None
    profile_url: str
    display_name: str | None
    ownership_status: OwnershipStatus
    confirmation_status: ConfirmationStatus
    confirmed_at: datetime | None = None  # when the user confirmed or rejected it
    evidence: list[EvidenceOut]
    created_at: datetime
