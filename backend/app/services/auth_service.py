"""Authentication business logic: registration, login, sessions, verification, reset, MFA."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pyotp
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import set_system_context, set_tenant
from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from app.models import ConsentRecord, Subscription, User, UserSession
from app.models.enums import ConsentAction, ConsentType, SubscriptionPlan, UserStatus
from app.security.encryption import decrypt, encrypt
from app.security.passwords import hash_password, needs_rehash, verify_password
from app.security.tokens import (
    TokenError,
    create_access_token,
    create_purpose_token,
    decode_purpose_token,
    fingerprint,
    hash_token,
    new_refresh_token,
)
from app.services import email as mailer
from app.services.audit import record_audit

TERMS_STATEMENT = "I have read and accept the ProfileFinder AI Terms of Service."
PRIVACY_STATEMENT = "I have read and accept the ProfileFinder AI Privacy Policy."


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


@dataclass
class IssuedSession:
    access_token: str
    refresh_token: str
    expires_in: int
    user: User


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _find_user_by_email(db: Session, email: str) -> User | None:
    set_system_context(db)  # pre-authentication lookup has no tenant yet
    try:
        return db.scalar(select(User).where(User.email == normalize_email(email)))
    finally:
        set_system_context(db, False)


# ----------------------------------------------------------------------------- register
def register(db: Session, *, full_name: str, email: str, password: str, ip: str | None, ua: str | None) -> None:
    """Create an account and send a verification e-mail.

    Always behaves the same from the caller's perspective whether or not the e-mail is
    already registered (prevents account enumeration); the owner of an existing account
    receives a notice instead.
    """
    settings = get_settings()
    email = normalize_email(email)
    existing = _find_user_by_email(db, email)
    if existing is not None:
        mailer.send_existing_account_email(email)
        return

    user = User(email=email, full_name=full_name, password_hash=hash_password(password))
    user.id = uuid.uuid4()
    set_tenant(db, user.id)
    db.add(user)
    db.flush()
    for ctype, statement in ((ConsentType.TERMS, TERMS_STATEMENT), (ConsentType.PRIVACY_POLICY, PRIVACY_STATEMENT)):
        db.add(
            ConsentRecord(
                user_id=user.id,
                consent_type=ctype,
                action=ConsentAction.GRANTED,
                policy_version=settings.consent_policy_version,
                statement=statement,
                ip_address=ip,
                user_agent=(ua or "")[:500] or None,
            )
        )
    db.add(Subscription(user_id=user.id, plan=SubscriptionPlan.FREE))
    record_audit(db, "auth.register", actor_id=user.id, actor_role=user.role, ip=ip, user_agent=ua)
    db.commit()  # only e-mail a link for an account that definitely exists
    _send_verification(user)


def _send_verification(user: User) -> None:
    token = create_purpose_token(
        user.id, "verify_email", timedelta(hours=get_settings().email_token_ttl_hours), email=user.email
    )
    mailer.send_verification_email(user.email, user.full_name, token)


def resend_verification(db: Session, email: str) -> None:
    user = _find_user_by_email(db, email)
    if user and not user.is_email_verified and user.status == UserStatus.ACTIVE:
        _send_verification(user)


def verify_email(db: Session, token: str, ip: str | None) -> User:
    try:
        payload = decode_purpose_token(token, "verify_email")
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise AppError("This verification link is invalid or has expired", code="invalid_token") from exc
    set_tenant(db, user_id)
    user = db.get(User, user_id)
    if user is None or user.email != payload.get("email"):
        raise AppError("This verification link is invalid or has expired", code="invalid_token")
    if not user.is_email_verified:
        user.is_email_verified = True
        user.email_verified_at = _now()
        record_audit(db, "auth.email_verified", actor_id=user.id, ip=ip)
    return user


# ----------------------------------------------------------------------------- login
def authenticate(db: Session, *, email: str, password: str, ip: str | None, ua: str | None) -> User:
    settings = get_settings()
    user = _find_user_by_email(db, email)
    generic = UnauthorizedError("Invalid e-mail or password", code="invalid_credentials")

    if user is None:
        verify_password(password, None)  # equalise timing
        raise generic
    set_tenant(db, user.id)

    if user.status != UserStatus.ACTIVE:
        verify_password(password, None)
        raise generic

    locked_until = _aware(user.locked_until)
    if locked_until and locked_until > _now():
        raise ForbiddenError("Too many failed attempts. Try again later or reset your password.", code="account_locked")

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.max_failed_logins:
            user.locked_until = _now() + timedelta(minutes=settings.lockout_minutes)
            user.failed_login_count = 0
            record_audit(db, "auth.account_locked", actor_id=user.id, ip=ip, user_agent=ua)
        record_audit(db, "auth.login_failed", actor_id=user.id, ip=ip, user_agent=ua)
        db.commit()  # persist the counter even though the request fails
        raise generic

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.failed_login_count = 0
    user.locked_until = None

    if not user.is_email_verified:
        db.commit()
        raise ForbiddenError("Please verify your e-mail address before signing in.", code="email_not_verified")
    return user


def create_mfa_challenge(user: User) -> str:
    ttl = timedelta(minutes=get_settings().mfa_challenge_ttl_minutes)
    return create_purpose_token(user.id, "mfa_challenge", ttl, ver=user.token_version)


def complete_mfa_login(db: Session, mfa_token: str, code: str, ip: str | None, ua: str | None) -> User:
    try:
        payload = decode_purpose_token(mfa_token, "mfa_challenge")
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise UnauthorizedError("Your sign-in session expired. Please sign in again.", code="invalid_token") from exc
    set_tenant(db, user_id)
    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE or user.token_version != payload.get("ver"):
        raise UnauthorizedError("Your sign-in session expired. Please sign in again.", code="invalid_token")
    if not user.mfa_enabled or not _verify_totp(user, code):
        record_audit(db, "auth.mfa_failed", actor_id=user.id, ip=ip, user_agent=ua)
        db.commit()
        raise UnauthorizedError("Invalid authentication code", code="invalid_mfa_code")
    return user


def issue_session(db: Session, user: User, ip: str | None, ua: str | None) -> IssuedSession:
    settings = get_settings()
    raw, digest = new_refresh_token()
    db.add(
        UserSession(
            user_id=user.id,
            refresh_token_hash=digest,
            ip_address=ip,
            user_agent=(ua or "")[:500] or None,
            expires_at=_now() + timedelta(days=settings.refresh_token_ttl_days),
        )
    )
    user.last_login_at = _now()
    record_audit(db, "auth.login", actor_id=user.id, actor_role=user.role, ip=ip, user_agent=ua)
    return IssuedSession(
        access_token=create_access_token(user.id, user.role, user.token_version),
        refresh_token=raw,
        expires_in=settings.access_token_ttl_minutes * 60,
        user=user,
    )


def refresh_session(db: Session, raw_token: str | None, ip: str | None, ua: str | None) -> IssuedSession:
    """Rotate a refresh token. Presenting an already-rotated token is treated as theft:
    every session of that user is revoked."""
    invalid = UnauthorizedError("Session expired. Please sign in again.", code="invalid_refresh_token")
    if not raw_token:
        raise invalid
    set_system_context(db)
    session = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == hash_token(raw_token)))
    set_system_context(db, False)
    if session is None:
        raise invalid
    set_tenant(db, session.user_id)

    if session.revoked_at is not None:
        if session.replaced_by_id is not None:
            _revoke_all_sessions(db, session.user_id)
            record_audit(db, "auth.refresh_token_reuse", actor_id=session.user_id, ip=ip, user_agent=ua)
            db.commit()
        raise invalid
    if _aware(session.expires_at) <= _now():
        raise invalid

    user = db.get(User, session.user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise invalid

    settings = get_settings()
    raw, digest = new_refresh_token()
    new_session = UserSession(
        user_id=user.id,
        refresh_token_hash=digest,
        ip_address=ip,
        user_agent=(ua or "")[:500] or None,
        created_at=session.created_at,
        expires_at=_now() + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(new_session)
    db.flush()
    session.revoked_at = _now()
    session.replaced_by_id = new_session.id
    return IssuedSession(
        access_token=create_access_token(user.id, user.role, user.token_version),
        refresh_token=raw,
        expires_in=settings.access_token_ttl_minutes * 60,
        user=user,
    )


def logout(db: Session, raw_token: str | None, ip: str | None) -> None:
    if not raw_token:
        return
    set_system_context(db)
    session = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == hash_token(raw_token)))
    set_system_context(db, False)
    if session is None:
        return
    set_tenant(db, session.user_id)
    if session.revoked_at is None:
        session.revoked_at = _now()
        record_audit(db, "auth.logout", actor_id=session.user_id, ip=ip)


def _revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    now = _now()
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))):
        s.revoked_at = now


def logout_everywhere(db: Session, user: User, ip: str | None) -> None:
    _revoke_all_sessions(db, user.id)
    user.token_version += 1  # invalidates outstanding access tokens immediately
    record_audit(db, "auth.logout_all", actor_id=user.id, ip=ip)


def revoke_session(db: Session, user: User, session_id: uuid.UUID, ip: str | None) -> UserSession:
    """Sign out one device. Its refresh token stops working; its short-lived access token expires."""
    session = db.scalar(
        select(UserSession).where(
            UserSession.id == session_id, UserSession.user_id == user.id, UserSession.revoked_at.is_(None)
        )
    )
    if session is None:
        raise NotFoundError("Session not found", code="session_not_found")
    session.revoked_at = _now()
    record_audit(db, "auth.session_revoked", actor_id=user.id, ip=ip, resource_type="session", resource_id=session.id)
    return session


def update_profile(db: Session, user: User, full_name: str, ip: str | None) -> User:
    if full_name != user.full_name:
        user.full_name = full_name
        record_audit(db, "account.profile_updated", actor_id=user.id, ip=ip, details={"fields": ["full_name"]})
    return user


# ----------------------------------------------------------------------------- e-mail change
EMAIL_CHANGE_TTL = timedelta(hours=1)


def _email_change_fp(user: User) -> str:
    """Binds a change link to the current address and session generation: it dies if the
    address changes some other way, or if the password is changed (token_version bump)."""
    return fingerprint(f"{user.email}|{user.token_version}")


def request_email_change(db: Session, user: User, new_email: str, password: str, ip: str | None) -> None:
    """Send a confirmation link to the new address. Responds identically whether or not
    the address is already registered, so it cannot be used to discover accounts."""
    if not verify_password(password, user.password_hash):
        raise AppError("Current password is incorrect", code="invalid_password")
    new = normalize_email(new_email)
    if new == user.email:
        raise AppError("That is already your e-mail address", code="same_email")

    record_audit(
        db, "account.email_change_requested", actor_id=user.id, ip=ip, details={"new_domain": new.split("@")[-1]}
    )
    if _find_user_by_email(db, new) is not None:
        mailer.send_email_in_use_notice(new)
        return
    token = create_purpose_token(user.id, "change_email", EMAIL_CHANGE_TTL, new_email=new, fp=_email_change_fp(user))
    mailer.send_email_change_verification(new, user.full_name, token)
    mailer.send_email_change_requested_notice(user.email, user.full_name, mailer.mask_email(new))


def confirm_email_change(db: Session, token: str, ip: str | None) -> User:
    invalid = AppError("This confirmation link is invalid or has expired", code="invalid_token")
    try:
        payload = decode_purpose_token(token, "change_email")
        user_id = uuid.UUID(payload["sub"])
        new = normalize_email(payload["new_email"])
    except (TokenError, KeyError, ValueError) as exc:
        raise invalid from exc
    set_tenant(db, user_id)
    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE or payload.get("fp") != _email_change_fp(user):
        raise invalid
    taken = ConflictError("That e-mail address is now used by another account", code="email_taken")
    if _find_user_by_email(db, new) is not None:
        raise taken

    old = user.email
    user.email = new
    user.is_email_verified = True  # opening the link proves control of the new address
    user.email_verified_at = _now()
    user.token_version += 1  # the sign-in identity changed: end every session
    _revoke_all_sessions(db, user.id)
    try:
        db.flush()
    except IntegrityError as exc:  # lost a race with a registration of the same address
        db.rollback()
        raise taken from exc
    record_audit(
        db,
        "account.email_changed",
        actor_id=user.id,
        ip=ip,
        details={"old_domain": old.split("@")[-1], "new_domain": new.split("@")[-1]},
    )
    mailer.send_email_changed_notice(old, user.full_name, mailer.mask_email(new))
    return user


def list_sessions(db: Session, user: User) -> list[UserSession]:
    return list(
        db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None), UserSession.expires_at > _now())
            .order_by(UserSession.last_used_at.desc())
        )
    )


# ----------------------------------------------------------------------------- passwords
def forgot_password(db: Session, email: str, ip: str | None) -> None:
    user = _find_user_by_email(db, email)
    if user is None or user.status != UserStatus.ACTIVE:
        return
    set_tenant(db, user.id)
    token = create_purpose_token(
        user.id,
        "reset_password",
        timedelta(minutes=get_settings().password_reset_ttl_minutes),
        fp=fingerprint(user.password_hash),
    )
    mailer.send_password_reset_email(user.email, user.full_name, token)
    record_audit(db, "auth.password_reset_requested", actor_id=user.id, ip=ip)


def reset_password(db: Session, token: str, new_password: str, ip: str | None) -> None:
    invalid = AppError("This reset link is invalid or has expired", code="invalid_token")
    try:
        payload = decode_purpose_token(token, "reset_password")
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise invalid from exc
    set_tenant(db, user_id)
    user = db.get(User, user_id)
    # The fingerprint ties the token to the current password: it is single-use.
    if user is None or payload.get("fp") != fingerprint(user.password_hash):
        raise invalid
    _set_password(db, user, new_password)
    # Proving control of the mailbox also verifies it.
    if not user.is_email_verified:
        user.is_email_verified = True
        user.email_verified_at = _now()
    record_audit(db, "auth.password_reset", actor_id=user.id, ip=ip)


def change_password(db: Session, user: User, current: str, new: str, ip: str | None) -> None:
    if not verify_password(current, user.password_hash):
        raise AppError("Current password is incorrect", code="invalid_password")
    _set_password(db, user, new)
    record_audit(db, "auth.password_changed", actor_id=user.id, ip=ip)


def _set_password(db: Session, user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    user.token_version += 1
    _revoke_all_sessions(db, user.id)


# ----------------------------------------------------------------------------- MFA (TOTP)
def _verify_totp(user: User, code: str) -> bool:
    if not user.mfa_secret_encrypted:
        return False
    return pyotp.TOTP(decrypt(user.mfa_secret_encrypted)).verify(code, valid_window=1)


def start_mfa_setup(db: Session, user: User) -> tuple[str, str]:
    if user.mfa_enabled:
        raise AppError("Two-factor authentication is already enabled", code="mfa_already_enabled")
    secret = pyotp.random_base32()
    user.mfa_secret_encrypted = encrypt(secret)
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=get_settings().app_name)
    return secret, uri


def enable_mfa(db: Session, user: User, code: str, ip: str | None) -> None:
    if user.mfa_enabled:
        raise AppError("Two-factor authentication is already enabled", code="mfa_already_enabled")
    if not _verify_totp(user, code):
        raise AppError("Invalid authentication code", code="invalid_mfa_code")
    user.mfa_enabled = True
    record_audit(db, "auth.mfa_enabled", actor_id=user.id, ip=ip)


def disable_mfa(db: Session, user: User, password: str, code: str, ip: str | None) -> None:
    if not user.mfa_enabled:
        raise AppError("Two-factor authentication is not enabled", code="mfa_not_enabled")
    if not verify_password(password, user.password_hash) or not _verify_totp(user, code):
        raise AppError("Invalid password or authentication code", code="invalid_credentials")
    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    record_audit(db, "auth.mfa_disabled", actor_id=user.id, ip=ip)
