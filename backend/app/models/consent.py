import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, UUIDPrimaryKey, str_enum, utcnow
from app.models.enums import ConsentAction, ConsentType, SubjectRelationship


class ConsentRecord(UUIDPrimaryKey, Base):
    """Append-only consent ledger.

    Rows are never updated or deleted (enforced by a PostgreSQL trigger). A revocation is a
    new row with ``action = revoked`` that points at the grant it revokes via ``revokes_id``.
    """

    __tablename__ = "consent_records"
    __table_args__ = (
        Index("ix_consent_records_user_id", "user_id"),
        Index("ix_consent_records_revokes_id", "revokes_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    consent_type: Mapped[ConsentType] = mapped_column(str_enum(ConsentType), nullable=False)
    action: Mapped[ConsentAction] = mapped_column(str_enum(ConsentAction), nullable=False)
    revokes_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("consent_records.id"))

    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_relationship: Mapped[SubjectRelationship | None] = mapped_column(str_enum(SubjectRelationship))
    subject_name: Mapped[str | None] = mapped_column(String(200))
    # Discovery scope: {"platforms": [...], "identifiers": {...}, "allow_photo_analysis": bool}
    scope: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    # Free-text attestation the user agreed to, stored verbatim for audit.
    statement: Mapped[str] = mapped_column(Text, nullable=False)

    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
