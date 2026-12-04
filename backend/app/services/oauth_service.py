"""Connecting accounts through each platform's official OAuth sign-in.

Flow (authorization code + PKCE):

1. ``start``: the signed-in user asks to connect. We create an **encrypted, signed,
   10-minute** ``state`` holding the user, platform, a nonce and the PKCE verifier (the
   verifier therefore never travels in clear), and an HttpOnly cookie holding a hash of the
   nonce that binds the flow to this browser.
2. The browser goes to the provider; the provider redirects to ``GET .../callback``.
3. ``complete``: the state must decrypt, be fresh, match the platform and the browser
   cookie, and be **unused** (single use). Then the code is exchanged, the account's own
   identity is read, and the tokens are stored encrypted.

The cookie binding stops an attacker from making a victim finish a flow the attacker
started, which would otherwise attach the victim's account to the attacker's profile.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import set_tenant
from app.core.errors import AppError, NotFoundError
from app.core.once import claim_once
from app.integrations.oauth import OAuthError, OAuthProvider, get_provider
from app.models import ConnectedAccount, User
from app.models.enums import ConnectedAccountStatus, Platform, UserStatus
from app.security.encryption import DecryptionError, decrypt, encrypt, seal, unseal
from app.services import dashboard_service
from app.services.audit import record_audit

logger = logging.getLogger("profilefinder.oauth")

STATE_TTL_SECONDS = 600
COOKIE_NAME = "pf_oauth"
COOKIE_PATH = "/api/v1/oauth"


def http_client() -> httpx.Client:
    """Provider HTTP client (fixed provider endpoints only). Replaced in tests."""
    return httpx.Client(timeout=10.0, trust_env=False)


def redirect_uri(platform: Platform, settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    base = (settings.oauth_redirect_base_url or settings.frontend_url).rstrip("/")
    return f"{base}{settings.api_prefix}/oauth/{platform.value}/callback"


def configured_provider(platform: Platform, settings: Settings | None = None) -> OAuthProvider:
    provider = get_provider(platform)
    if provider is None or provider.credentials(settings or get_settings()) is None:
        raise AppError(
            f"Connecting {platform.value} accounts is not available on this service yet.",
            code="oauth_not_available",
            status_code=404,
        )
    return provider


def _nonce_hash(nonce: str) -> str:
    return hashlib.sha256(nonce.encode()).hexdigest()


def _check_limit(db: Session, user: User) -> None:
    usage = dashboard_service.plan_usage(db, user)
    if usage.connected_accounts_used >= usage.connected_accounts_limit:
        raise AppError(
            f"Your {usage.plan_name} plan allows {usage.connected_accounts_limit} connected accounts. "
            "Disconnect one to connect another.",
            code="plan_limit_connected_accounts",
            status_code=403,
        )


# --------------------------------------------------------------------------- start
def start(db: Session, user: User, platform: Platform) -> tuple[str, str]:
    """Return ``(authorization_url, cookie_value)``."""
    settings = get_settings()
    provider = configured_provider(platform, settings)
    _check_limit(db, user)

    nonce = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    state = seal({"u": str(user.id), "p": platform.value, "n": nonce, "v": verifier})
    params = {
        "response_type": "code",
        "client_id": provider.credentials(settings)[0],
        "redirect_uri": redirect_uri(platform, settings),
        "scope": " ".join(provider.scopes),
        "state": state,
        **provider.authorize_params(),
    }
    if provider.pkce:
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        params |= {"code_challenge": challenge, "code_challenge_method": "S256"}
    record_audit(
        db,
        "oauth.connect_started",
        actor_id=user.id,
        resource_type="connected_account",
        details={"platform": platform.value},
    )
    return f"{provider.authorize_url}?{urlencode(params)}", _nonce_hash(nonce)


# --------------------------------------------------------------------------- callback
def _read_state(state: str, platform: Platform, cookie: str | None) -> dict:
    try:
        data = unseal(state, STATE_TTL_SECONDS)
    except DecryptionError as exc:
        raise OAuthError("invalid_state") from exc
    if data.get("p") != platform.value:
        raise OAuthError("invalid_state")
    if not cookie or not secrets.compare_digest(cookie, _nonce_hash(data["n"])):
        raise OAuthError("invalid_state")
    if not claim_once(f"oauth:{data['n']}", STATE_TTL_SECONDS):
        raise OAuthError("invalid_state")
    return data


def complete(
    db: Session,
    platform: Platform,
    *,
    code: str | None,
    state: str | None,
    provider_error: str | None,
    cookie: str | None,
    ip: str | None,
) -> ConnectedAccount:
    settings = get_settings()
    if not state:
        raise OAuthError("invalid_state")
    data = _read_state(state, platform, cookie)
    user_id = uuid.UUID(data["u"])
    set_tenant(db, user_id)
    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise OAuthError("invalid_state")
    if provider_error:
        # The user declined (access_denied) or the provider refused the request.
        record_audit(db, "oauth.connect_declined", actor_id=user.id, ip=ip, details={"platform": platform.value})
        raise OAuthError("denied" if provider_error == "access_denied" else "provider_error")
    if not code:
        raise OAuthError("invalid_state")
    try:
        provider = configured_provider(platform, settings)
    except AppError as exc:
        raise OAuthError("not_configured") from exc

    with http_client() as client:
        token = provider.exchange(client, settings, code, redirect_uri(platform, settings), data["v"])
        identity = provider.identity(client, token)

    account = db.scalar(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == user.id,
            ConnectedAccount.platform == platform,
            ConnectedAccount.external_account_id == identity.external_id,
        )
    )
    if account is None:
        try:
            _check_limit(db, user)
        except AppError as exc:
            raise OAuthError("limit_reached") from exc
        account = ConnectedAccount(user_id=user.id, platform=platform, external_account_id=identity.external_id)
        db.add(account)
    account.username = identity.username
    account.display_name = identity.display_name
    account.profile_url = identity.profile_url
    account.links = list(identity.links)
    account.access_token_encrypted = encrypt(token.access_token)
    account.refresh_token_encrypted = encrypt(token.refresh_token) if token.refresh_token else None
    account.token_expires_at = datetime.now(UTC) + timedelta(seconds=token.expires_in) if token.expires_in else None
    account.scopes = list(token.scopes)
    account.status = ConnectedAccountStatus.ACTIVE
    account.disconnected_at = None
    db.flush()
    record_audit(
        db,
        "oauth.account_connected",
        actor_id=user.id,
        resource_type="connected_account",
        resource_id=account.id,
        ip=ip,
        details={"platform": platform.value},
    )
    return account


# --------------------------------------------------------------------------- list / disconnect
def list_accounts(db: Session, user: User) -> list[ConnectedAccount]:
    return list(
        db.scalars(
            select(ConnectedAccount)
            .where(ConnectedAccount.user_id == user.id, ConnectedAccount.status == ConnectedAccountStatus.ACTIVE)
            .order_by(ConnectedAccount.platform, ConnectedAccount.created_at)
        )
    )


def disconnect(db: Session, user: User, platform: Platform, ip: str | None, ua: str | None) -> int:
    """Revoke at the provider (best effort) and delete the stored account and tokens."""
    settings = get_settings()
    accounts = [a for a in list_accounts(db, user) if a.platform == platform]
    if not accounts:
        raise NotFoundError("No connected account on this platform", code="account_not_found")
    provider = get_provider(platform)
    with http_client() as client:
        for account in accounts:
            if provider and account.access_token_encrypted:
                try:
                    provider.revoke(client, settings, decrypt(account.access_token_encrypted))
                except Exception:  # noqa: BLE001 — the local copy is deleted regardless
                    logger.warning("Token revocation failed for a %s account", platform.value)
            db.delete(account)
    db.flush()
    record_audit(
        db,
        "oauth.account_disconnected",
        actor_id=user.id,
        resource_type="connected_account",
        ip=ip,
        user_agent=ua,
        details={"platform": platform.value, "accounts": len(accounts)},
    )
    return len(accounts)
