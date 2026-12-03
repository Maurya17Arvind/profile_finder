"""Signed tokens: access JWTs, purpose-bound one-time tokens and opaque refresh tokens."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import get_settings

ALGORITHM = "HS256"


class TokenError(Exception):
    pass


def _encode(claims: dict[str, Any], ttl: timedelta) -> str:
    now = datetime.now(UTC)
    payload = {**claims, "iat": now, "exp": now + ttl, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, get_settings().secret_key, algorithm=ALGORITHM)


def _decode(token: str, purpose: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Token has expired") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid token") from exc
    if payload.get("purpose") != purpose:
        raise TokenError("Invalid token purpose")
    return payload


def create_access_token(user_id: uuid.UUID, role: str, token_version: int) -> str:
    ttl = timedelta(minutes=get_settings().access_token_ttl_minutes)
    return _encode({"sub": str(user_id), "role": role, "ver": token_version, "purpose": "access"}, ttl)


def decode_access_token(token: str) -> dict[str, Any]:
    return _decode(token, "access")


def create_purpose_token(user_id: uuid.UUID, purpose: str, ttl: timedelta, **extra: Any) -> str:
    """Short-lived token for e-mail verification, password reset and MFA challenges."""
    return _encode({"sub": str(user_id), "purpose": purpose, **extra}, ttl)


def decode_purpose_token(token: str, purpose: str) -> dict[str, Any]:
    return _decode(token, purpose)


def new_refresh_token() -> tuple[str, str]:
    """Return ``(raw_token, sha256_hex)``; only the hash is stored server-side."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def fingerprint(value: str) -> str:
    """Short, non-reversible fingerprint (e.g. of a password hash) used to make reset
    tokens single-use: once the password changes, the fingerprint no longer matches."""
    return hashlib.sha256(value.encode()).hexdigest()[:16]
