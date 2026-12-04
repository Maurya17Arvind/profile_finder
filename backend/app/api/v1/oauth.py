from fastapi import APIRouter, Cookie, Depends, Query, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import ClientInfo, client_info, get_current_user, require_verified_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce
from app.integrations.oauth import OAuthError
from app.models import User
from app.models.enums import Platform
from app.schemas.auth import MessageResponse
from app.schemas.oauth import ConnectedAccountOut, ConnectStart
from app.services import oauth_service
from app.services.oauth_service import COOKIE_NAME, COOKIE_PATH, STATE_TTL_SECONDS

router = APIRouter(prefix="/oauth", tags=["oauth"])


def _frontend(path: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}{path}"


@router.get("/accounts", response_model=list[ConnectedAccountOut])
def list_accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return oauth_service.list_accounts(db, user)


@router.post("/{platform}/connect", response_model=ConnectStart)
def connect(
    platform: Platform,
    response: Response,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    """Start connecting an account. The browser must then be sent to ``authorization_url``."""
    enforce(f"oauth:connect:{user.id}", 10)
    url, cookie = oauth_service.start(db, user, platform)
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        cookie,
        max_age=STATE_TTL_SECONDS,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",  # sent on the provider's top-level redirect back to us
    )
    return ConnectStart(authorization_url=url)


@router.get("/{platform}/callback", include_in_schema=True, response_class=RedirectResponse, status_code=302)
def callback(
    platform: Platform,
    code: str | None = Query(default=None, max_length=2048),
    state: str | None = Query(default=None, max_length=4096),
    error: str | None = Query(default=None, max_length=200),
    pf_oauth: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Where the provider sends the browser back. Always redirects to the Integrations page."""
    try:
        oauth_service.complete(db, platform, code=code, state=state, provider_error=error, cookie=pf_oauth, ip=info.ip)
        target = _frontend(f"/app/integrations?connected={platform.value}")
    except OAuthError as exc:
        db.commit()  # keep the audit record of a declined attempt
        target = _frontend(f"/app/integrations?oauth_error={exc.code}&platform={platform.value}")
    redirect = RedirectResponse(target, status_code=302)
    redirect.delete_cookie(COOKIE_NAME, path=COOKIE_PATH)
    return redirect


@router.delete("/{platform}/disconnect", response_model=MessageResponse)
def disconnect(
    platform: Platform,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    """Revoke access at the platform (best effort) and delete the stored account and tokens."""
    count = oauth_service.disconnect(db, user, platform, info.ip, info.user_agent)
    noun = "account" if count == 1 else "accounts"
    return MessageResponse(message=f"Disconnected {count} {platform.value} {noun}. Its access tokens were deleted.")
