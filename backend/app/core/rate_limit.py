"""Fixed-window rate limiter backed by Redis, with an in-process fallback.

The fallback keeps the API usable (and still protected per-process) if Redis is briefly
unavailable; production deployments always have Redis.
"""

import logging
import threading
import time

import redis

from app.core.config import get_settings
from app.core.errors import RateLimitError

logger = logging.getLogger("profilefinder.ratelimit")


class RateLimiter:
    def __init__(self, redis_url: str | None) -> None:
        self._redis = redis.Redis.from_url(redis_url, socket_timeout=0.5) if redis_url else None
        self._memory: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Register a hit. Returns ``(allowed, retry_after_seconds)``."""
        bucket = int(time.time() // window_seconds)
        full_key = f"rl:{key}:{bucket}"
        retry_after = window_seconds - int(time.time() % window_seconds)
        if self._redis is not None:
            try:
                pipe = self._redis.pipeline()
                pipe.incr(full_key)
                pipe.expire(full_key, window_seconds)
                count = pipe.execute()[0]
                return count <= limit, retry_after
            except redis.RedisError:
                logger.warning("Redis unavailable for rate limiting; using in-process fallback")
        with self._lock:
            count, expires = self._memory.get(full_key, (0, time.time() + window_seconds))
            count += 1
            self._memory[full_key] = (count, expires)
            if len(self._memory) > 10_000:
                now = time.time()
                self._memory = {k: v for k, v in self._memory.items() if v[1] > now}
        return count <= limit, retry_after

    def reset(self) -> None:
        with self._lock:
            self._memory.clear()


_limiter: RateLimiter | None = None


def get_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        settings = get_settings()
        _limiter = RateLimiter(None if settings.environment == "test" else settings.redis_url)
    return _limiter


def enforce(key: str, limit: int, window_seconds: int = 60) -> None:
    if not get_settings().rate_limit_enabled:
        return
    allowed, retry_after = get_limiter().hit(key, limit, window_seconds)
    if not allowed:
        raise RateLimitError("Too many requests. Please try again later.", headers={"Retry-After": str(retry_after)})
