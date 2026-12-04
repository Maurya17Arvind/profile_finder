"""Symmetric encryption for secrets at rest (OAuth tokens, MFA secrets).

The key comes from ``ENCRYPTION_KEY`` which, in production, is injected from a managed
secret store (AWS Secrets Manager / KMS). Multiple comma-separated keys are supported for
rotation: the first key encrypts, all keys are tried for decryption.
"""

import base64
import hashlib
import json
import time
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings


class DecryptionError(Exception):
    pass


@lru_cache
def _cipher() -> MultiFernet:
    settings = get_settings()
    keys = [k.strip() for k in settings.encryption_key.split(",") if k.strip()]
    if not keys:
        # Development fallback: derive a key from SECRET_KEY. get_settings() refuses to
        # start in production without ENCRYPTION_KEY.
        derived = base64.urlsafe_b64encode(hashlib.sha256(settings.secret_key.encode()).digest())
        keys = [derived.decode()]
    return MultiFernet([Fernet(k) for k in keys])


def encrypt(plaintext: str) -> str:
    return _cipher().encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str) -> str:
    try:
        return _cipher().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise DecryptionError("Unable to decrypt value") from exc


def seal(data: dict) -> str:
    """Encrypt and authenticate a small JSON payload (opaque, URL-safe, timestamped)."""
    return _cipher().encrypt(json.dumps(data, separators=(",", ":")).encode()).decode()


def unseal(token: str, max_age_seconds: int) -> dict:
    """Inverse of ``seal``. Raises ``DecryptionError`` if tampered with, malformed or older than ``max_age_seconds``."""
    try:
        return json.loads(_cipher().decrypt_at_time(token.encode(), max_age_seconds, int(time.time())))
    except (InvalidToken, ValueError) as exc:
        raise DecryptionError("Invalid or expired value") from exc
