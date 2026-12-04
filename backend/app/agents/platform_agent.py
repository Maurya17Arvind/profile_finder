"""Platform Integration Agent: runs one adapter safely.

* Outbound rate limit per platform (shared across workers through Redis).
* Short in-process retries with exponential backoff for transient failures; longer waits
  are handed back to Celery so a worker is never blocked for minutes.
* Every outcome is turned into a step status. Unexpected exceptions never leak details.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.core.config import Settings
from app.core.rate_limit import get_limiter
from app.integrations.base import (
    AdapterUnavailable,
    LookupRequest,
    LookupResult,
    PermanentAdapterError,
    PlatformAdapter,
    TransientAdapterError,
)
from app.integrations.safe_http import SafeFetcher

logger = logging.getLogger("profilefinder.agents.platform")

COMPLETED, UNAVAILABLE, FAILED, RETRYING = "completed", "unavailable", "failed", "retrying"

# Outbound calls per platform per minute, across all workers.
OUTBOUND_PER_MINUTE = 30
IN_PROCESS_ATTEMPTS = 2
MAX_IN_PROCESS_WAIT = 5.0


@dataclass
class StepOutcome:
    status: str
    result: LookupResult = field(default_factory=LookupResult)
    message: str | None = None
    retry_after: float | None = None


class PlatformIntegrationAgent:
    def __init__(self, fetcher: SafeFetcher, settings: Settings, sleep: Callable[[float], None] = time.sleep) -> None:
        self.fetcher = fetcher
        self.settings = settings
        self.sleep = sleep

    def _throttle(self, adapter: PlatformAdapter) -> None:
        # Local sources (the user's connected accounts) have no platform and make no outbound calls.
        platform = getattr(adapter, "platform", None)
        if platform is None or not self.settings.rate_limit_enabled:
            return
        allowed, retry_after = get_limiter().hit(f"outbound:{platform.value}", OUTBOUND_PER_MINUTE, 60)
        if not allowed:
            raise TransientAdapterError(
                f"{adapter.display_name} is busy; trying again shortly", code="rate_limited", retry_after=retry_after
            )

    def run(self, adapter: PlatformAdapter, request: LookupRequest) -> StepOutcome:
        prepare = getattr(adapter, "prepare", None)
        if prepare is not None:
            try:
                prepare(self.settings)
            except Exception:  # noqa: BLE001 — a failed re-check shows up in the state below
                logger.exception("Preparing %s failed", adapter.display_name)
        if not adapter.state(self.settings).available:
            return StepOutcome(UNAVAILABLE, message=adapter.state(self.settings).reason)
        last: TransientAdapterError | None = None
        for attempt in range(IN_PROCESS_ATTEMPTS):
            try:
                self._throttle(adapter)
                return StepOutcome(COMPLETED, result=adapter.lookup(request, self.fetcher, self.settings))
            except AdapterUnavailable as exc:
                return StepOutcome(UNAVAILABLE, message=exc.message)
            except PermanentAdapterError as exc:
                return StepOutcome(FAILED, message=exc.message)
            except TransientAdapterError as exc:
                last = exc
                wait = exc.retry_after if exc.retry_after is not None else 2.0**attempt
                if attempt + 1 < IN_PROCESS_ATTEMPTS and wait <= MAX_IN_PROCESS_WAIT:
                    self.sleep(wait)
                    continue
                break
            except Exception:  # noqa: BLE001 — never let one adapter's bug break the job
                logger.exception("Source %s crashed", adapter.display_name)
                return StepOutcome(FAILED, message="An unexpected error occurred while checking this source.")
        assert last is not None  # noqa: S101 — the loop only breaks after a transient error
        return StepOutcome(RETRYING, message=last.message, retry_after=last.retry_after)
