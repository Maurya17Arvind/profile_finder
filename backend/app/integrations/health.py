"""Results of integration health checks, shared by the API and the workers.

A platform whose API needs a key is only reported AVAILABLE after a real request with that key
succeeded. Results live in Redis (keyed by environment) with an in-process fallback.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import asdict, dataclass

import redis

from app.core.config import get_settings

logger = logging.getLogger("profilefinder.integrations.health")

# A stored result is forgotten after this long; the platform then counts as unchecked.
RECORD_TTL_SECONDS = 2 * 3600

_memory: dict[str, tuple[float, str]] = {}
_lock = threading.Lock()
_clients: dict[str, redis.Redis] = {}


@dataclass(frozen=True)
class HealthRecord:
    ok: bool
    # User-facing explanation when not ok (never contains the key or provider internals).
    reason: str
    # True when the failure is temporary (quota, outage) rather than a configuration problem.
    temporary: bool
    checked_at: float

    @property
    def age(self) -> float:
        return time.time() - self.checked_at


def _key(platform: str) -> str:
    return f"pf:{get_settings().environment}:integration_health:{platform}"


def _redis() -> redis.Redis | None:
    url = get_settings().redis_url
    if not url:
        return None
    if url not in _clients:
        _clients[url] = redis.Redis.from_url(url, socket_timeout=0.5)
    return _clients[url]


def record(platform: str, *, ok: bool, reason: str = "", temporary: bool = False) -> HealthRecord:
    rec = HealthRecord(ok=ok, reason=reason, temporary=temporary, checked_at=time.time())
    payload = json.dumps(asdict(rec))
    key = _key(platform)
    with _lock:
        _memory[key] = (rec.checked_at + RECORD_TTL_SECONDS, payload)
    client = _redis()
    if client is not None:
        try:
            client.set(key, payload, ex=RECORD_TTL_SECONDS)
        except redis.RedisError:
            logger.warning("Redis unavailable; health of %s kept in this process only", platform)
    return rec


def get(platform: str) -> HealthRecord | None:
    key = _key(platform)
    payload: str | bytes | None = None
    client = _redis()
    if client is not None:
        try:
            payload = client.get(key)
        except redis.RedisError:
            payload = None
    if payload is None:
        with _lock:
            expires, cached = _memory.get(key, (0.0, None))
        payload = cached if expires > time.time() else None
    if payload is None:
        return None
    try:
        return HealthRecord(**json.loads(payload))
    except (TypeError, ValueError):
        return None


def reset() -> None:
    """Tests only: forget every result for the current environment."""
    with _lock:
        _memory.clear()
    client = _redis()
    if client is not None:
        try:
            for key in client.scan_iter(f"pf:{get_settings().environment}:integration_health:*"):
                client.delete(key)
        except redis.RedisError:
            pass
