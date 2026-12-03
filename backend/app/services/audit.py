import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit(
    db: Session,
    action: str,
    *,
    actor_id: uuid.UUID | None = None,
    actor_role: str | None = None,
    subject_id: uuid.UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | uuid.UUID | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an audit event. Never put secrets, tokens or passwords in ``details``."""
    entry = AuditLog(
        action=action,
        actor_user_id=actor_id,
        actor_role=actor_role,
        subject_user_id=subject_id if subject_id is not None else actor_id,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        ip_address=ip,
        user_agent=(user_agent or "")[:500] or None,
        details=details or {},
    )
    db.add(entry)
    return entry
