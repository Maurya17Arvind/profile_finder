import uuid
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db, set_tenant
from app.core.errors import ForbiddenError, UnauthorizedError
from app.models import User
from app.models.enums import UserRole, UserStatus
from app.security.tokens import TokenError, decode_access_token

_bearer = HTTPBearer(auto_error=False)


@dataclass
class ClientInfo:
    ip: str | None
    user_agent: str | None


def client_info(request: Request) -> ClientInfo:
    # Behind a trusted proxy, uvicorn's --proxy-headers populates request.client correctly.
    return ClientInfo(
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise UnauthorizedError()
    try:
        payload = decode_access_token(creds.credentials)
    except TokenError as exc:
        raise UnauthorizedError(str(exc), code="invalid_token") from exc

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token", code="invalid_token") from exc

    # Scope every query in this request to the authenticated tenant (PostgreSQL RLS).
    set_tenant(db, user_id)
    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE or user.token_version != payload.get("ver"):
        raise UnauthorizedError("Session is no longer valid", code="invalid_token")
    return user


def require_verified_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_email_verified:
        raise ForbiddenError("Please verify your e-mail address first", code="email_not_verified")
    return user


def require_roles(*roles: UserRole):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError("You do not have permission to perform this action")
        return user

    return checker


def require_xhr(request: Request) -> None:
    """CSRF defence for cookie-authenticated endpoints (refresh/logout).

    Browsers cannot attach custom headers to cross-site form posts, and CORS preflight
    blocks cross-origin scripts, so requiring this header blocks CSRF in addition to the
    ``SameSite=Strict`` refresh cookie.
    """
    if request.headers.get("x-requested-with", "").lower() != "xmlhttprequest":
        raise ForbiddenError("Missing X-Requested-With header", code="csrf_check_failed")
