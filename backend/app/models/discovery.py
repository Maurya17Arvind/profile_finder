import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, Timestamps, UUIDPrimaryKey, str_enum, utcnow
from app.models.enums import (
    ConfirmationStatus,
    ConnectedAccountStatus,
    EventLevel,
    JobStatus,
    OwnershipStatus,
    Platform,
    UploadStatus,
)


class Upload(UUIDPrimaryKey, Base):
    """Temporary, encrypted photograph upload. Never used for identity matching and
    deleted automatically at ``expires_at``."""

    __tablename__ = "uploads"
    __table_args__ = (Index("ix_uploads_user_id", "user_id"), Index("ix_uploads_expires_at", "expires_at"))

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[UploadStatus] = mapped_column(
        str_enum(UploadStatus), default=UploadStatus.PENDING_SCAN, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DiscoveryJob(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "discovery_jobs"
    __table_args__ = (
        Index("ix_discovery_jobs_user_id_created", "user_id", "created_at"),
        Index("ix_discovery_jobs_status", "status"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_discovery_jobs_idempotency"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    consent_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("consent_records.id"), nullable=False)
    upload_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("uploads.id", ondelete="SET NULL"))
    status: Mapped[JobStatus] = mapped_column(str_enum(JobStatus), default=JobStatus.QUEUED, nullable=False)

    subject_name: Mapped[str] = mapped_column(String(200), nullable=False)
    usernames: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(2048))
    platforms: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    # Per-platform progress: {"youtube": {"status": "completed", "results": 2}, ...}
    progress: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)

    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    task_id: Mapped[str | None] = mapped_column(String(255))
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    profiles: Mapped[list["DiscoveredProfile"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    events: Mapped[list["JobEvent"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="JobEvent.created_at"
    )


class JobEvent(UUIDPrimaryKey, Base):
    __tablename__ = "job_events"
    __table_args__ = (Index("ix_job_events_job_id_created", "job_id", "created_at"),)

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("discovery_jobs.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    level: Mapped[EventLevel] = mapped_column(str_enum(EventLevel), default=EventLevel.INFO, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped[DiscoveryJob] = relationship(back_populates="events")


class ConnectedAccount(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "connected_accounts"
    __table_args__ = (
        Index("ix_connected_accounts_user_id", "user_id"),
        UniqueConstraint("user_id", "platform", "external_account_id", name="uq_connected_accounts_identity"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[Platform] = mapped_column(str_enum(Platform), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str | None] = mapped_column(String(255))
    display_name: Mapped[str | None] = mapped_column(String(255))
    profile_url: Mapped[str | None] = mapped_column(String(2048))
    # Fernet-encrypted; never exposed via API or admin tooling.
    access_token_encrypted: Mapped[str | None] = mapped_column(Text)
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scopes: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    # Outbound links the owner publishes on this account (e.g. in a channel description).
    links: Mapped[list] = mapped_column(JSONType, default=list, nullable=False, server_default="[]")
    status: Mapped[ConnectedAccountStatus] = mapped_column(
        str_enum(ConnectedAccountStatus), default=ConnectedAccountStatus.ACTIVE, nullable=False
    )
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DiscoveredProfile(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "discovered_profiles"
    __table_args__ = (
        Index("ix_discovered_profiles_user_id", "user_id"),
        UniqueConstraint("job_id", "normalized_url", name="uq_discovered_profiles_job_url"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("discovery_jobs.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[Platform] = mapped_column(str_enum(Platform), nullable=False)
    username: Mapped[str | None] = mapped_column(String(255))
    profile_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    ownership_status: Mapped[OwnershipStatus] = mapped_column(
        str_enum(OwnershipStatus), default=OwnershipStatus.UNCONFIRMED, nullable=False
    )
    confirmation_status: Mapped[ConfirmationStatus] = mapped_column(
        str_enum(ConfirmationStatus), default=ConfirmationStatus.PENDING, nullable=False
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extra: Mapped[dict] = mapped_column("metadata", JSONType, default=dict, nullable=False)

    job: Mapped[DiscoveryJob] = relationship(back_populates="profiles")
    evidence: Mapped[list["ProfileEvidence"]] = relationship(back_populates="profile", cascade="all, delete-orphan")


class ProfileEvidence(UUIDPrimaryKey, Base):
    __tablename__ = "profile_evidence"
    __table_args__ = (Index("ix_profile_evidence_profile_id", "profile_id"),)

    profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("discovered_profiles.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # oauth_connection | website_link | reciprocal_link | verified_account_link | user_supplied_username | user_review
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    profile: Mapped[DiscoveredProfile] = relationship(back_populates="evidence")
