"""Single-use markers (e.g. an OAuth ``state`` may be redeemed once).

Redis ``SET NX EX`` makes the claim atomic across API processes. If Redis is briefly
unavailable an in-process set is used, which still blocks replays within one process.
"""

import threading
import time

import redis

from app.core.config import get_settings

_memory: dict[str, float] = {}
_lock = threading.Lock()
_client: redis.Redis | None = None


def _redis() -> redis.Redis | None:
    global _client
    url = get_settings().redis_url
    if _client is None and url:
        _client = redis.Redis.from_url(url, socket_timeout=0.5)
    return _client


def claim_once(key: str, ttl_seconds: int) -> bool:
    """Return True the first time ``key`` is claimed within ``ttl_seconds``, else False."""
    full = f"once:{key}"
    client = _redis()
    if client is not None:
        try:
            return bool(client.set(full, "1", nx=True, ex=ttl_seconds))
        except redis.RedisError:
            pass
    now = time.time()
    with _lock:
        for k in [k for k, exp in _memory.items() if exp <= now]:
            del _memory[k]
        if full in _memory:
            return False
        _memory[full] = now + ttl_seconds
        return True


def reset() -> None:
    with _lock:
        _memory.clear()
