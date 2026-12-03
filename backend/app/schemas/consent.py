import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ConsentAction, ConsentType, Platform, SubjectRelationship

SOCIAL_PLATFORMS = [p for p in Platform if p != Platform.WEBSITE]


class ConsentScope(BaseModel):
    platforms: list[Platform] = Field(min_length=1)
    allow_photo_analysis: bool = False

    @field_validator("platforms")
    @classmethod
    def _social_only(cls, v: list[Platform]) -> list[Platform]:
        if Platform.WEBSITE in v:
            raise ValueError("'website' is an identifier, not a platform")
        return sorted(set(v), key=lambda p: p.value)


class ConsentDraft(BaseModel):
    """What the consent covers. Previewable before the user attests to anything."""

    subject_relationship: SubjectRelationship
    subject_name: str = Field(min_length=2, max_length=200)
    scope: ConsentScope
    expires_in_days: int = Field(default=90, ge=1, le=365)
    authorization_reference: str | None = Field(default=None, max_length=500)

    @field_validator("subject_name")
    @classmethod
    def _strip(cls, v: str) -> str:
        return " ".join(v.split())

    @model_validator(mode="after")
    def _authorization(self) -> "ConsentDraft":
        if self.subject_relationship == SubjectRelationship.AUTHORIZED_SUBJECT and not (
            self.authorization_reference and self.authorization_reference.strip()
        ):
            raise ValueError("Describe how the subject authorised this search (authorization_reference)")
        return self


class ConsentGrantRequest(ConsentDraft):
    # Explicit attestations — each must be true.
    confirms_identity_or_authorization: bool
    confirms_lawful_use: bool

    @model_validator(mode="after")
    def _attestations(self) -> "ConsentGrantRequest":
        if not self.confirms_identity_or_authorization:
            raise ValueError("You must confirm you are the subject or are explicitly authorised by them")
        if not self.confirms_lawful_use:
            raise ValueError("You must confirm the results will be used lawfully")
        return self


class ConsentPreview(BaseModel):
    statement: str
    policy_version: str
    expires_at: datetime


class ConsentRevokeRequest(BaseModel):
    consent_id: uuid.UUID | None = Field(default=None, description="Omit to revoke every active discovery consent")
    delete_data: bool = Field(default=False, description="Also delete discovery data gathered under the consent")
    reason: str | None = Field(default=None, max_length=1000)


class ConsentRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    consent_type: ConsentType
    action: ConsentAction
    revokes_id: uuid.UUID | None
    policy_version: str
    subject_relationship: SubjectRelationship | None
    subject_name: str | None
    scope: dict
    statement: str
    created_at: datetime
    expires_at: datetime | None


class ActiveConsentOut(ConsentRecordOut):
    is_active: bool = True


class ConsentOverview(BaseModel):
    active: list[ActiveConsentOut]
    history: list[ConsentRecordOut]
    policy_version: str


class RevokeResult(BaseModel):
    revoked_consent_ids: list[uuid.UUID]
    cancelled_job_ids: list[uuid.UUID]
    deletion_request_id: uuid.UUID | None
