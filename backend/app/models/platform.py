import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Timestamps, UUIDPrimaryKey, str_enum, utcnow
from app.models.enums import (
    DeletionScope,
    DeletionStatus,
    IntegrationStatus,
    Platform,
    ReportStatus,
    SubscriptionPlan,
    SubscriptionStatus,
)


class PlatformIntegration(UUIDPrimaryKey, Timestamps, Base):
    """Global (non-tenant) table describing the real status of each platform adapter."""

    __tablename__ = "platform_integrations"

    platform: Mapped[Platform] = mapped_column(str_enum(Platform), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[IntegrationStatus] = mapped_column(
        str_enum(IntegrationStatus), default=IntegrationStatus.NOT_CONFIGURED, nullable=False
    )
    supports_oauth: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_public_lookup: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status_reason: Mapped[str | None] = mapped_column(Text)
    docs_url: Mapped[str | None] = mapped_column(String(512))
    # Non-secret configuration only (scopes, rate limits). Secrets live in the environment.
    config: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Report(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "reports"
    __table_args__ = (Index("ix_reports_user_id", "user_id"), Index("ix_reports_job_id", "job_id"))

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("discovery_jobs.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[ReportStatus] = mapped_column(str_enum(ReportStatus), default=ReportStatus.PENDING, nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(512))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    summary: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Subscription(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "subscriptions"
    __table_args__ = (Index("ix_subscriptions_user_id", "user_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    plan: Mapped[SubscriptionPlan] = mapped_column(
        str_enum(SubscriptionPlan), default=SubscriptionPlan.FREE, nullable=False
    )
    status: Mapped[SubscriptionStatus] = mapped_column(
        str_enum(SubscriptionStatus), default=SubscriptionStatus.ACTIVE, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    provider: Mapped[str | None] = mapped_column(String(32))
    provider_customer_id: Mapped[str | None] = mapped_column(String(255))
    provider_subscription_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    seats: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class AuditLog(UUIDPrimaryKey, Base):
    """Append-only security audit trail (UPDATE/DELETE blocked by trigger on PostgreSQL)."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_actor", "actor_user_id"),
        Index("ix_audit_logs_subject", "subject_user_id"),
        Index("ix_audit_logs_created_at", "created_at"),
        Index("ix_audit_logs_action", "action"),
    )

    # No FK: audit history must outlive the users it mentions.
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    actor_role: Mapped[str | None] = mapped_column(String(32))
    subject_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str | None] = mapped_column(String(64))
    resource_id: Mapped[str | None] = mapped_column(String(64))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(500))
    details: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DeletionRequest(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "deletion_requests"
    __table_args__ = (Index("ix_deletion_requests_user_id", "user_id"), Index("ix_deletion_requests_status", "status"))

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scope: Mapped[DeletionScope] = mapped_column(str_enum(DeletionScope), nullable=False)
    status: Mapped[DeletionStatus] = mapped_column(
        str_enum(DeletionStatus), default=DeletionStatus.PENDING, nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    details: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
