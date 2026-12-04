"""YouTube: channel lookup through the official YouTube Data API v3 (API key, public data only).

* **Status is earned, not assumed.** Without ``YOUTUBE_API_KEY`` the integration is
  ``not_configured``. With a key it is only ``available`` after a real request with that key
  succeeded (``check_health``, run hourly by the scheduler and before a job when stale).
* **Lookup** resolves each username the user supplied as a channel *handle*
  (``channels?part=snippet&forHandle=@name``, 1 quota unit each). A handle match alone does not
  prove the channel is the user's, so it is reported as evidence, never as ownership.
* The key is sent in the ``X-Goog-Api-Key`` header, never in a URL, so it cannot leak into
  access logs. Only the fixed Google API host is contacted.
"""

from __future__ import annotations

import logging
import re

import httpx

from app.core.config import Settings
from app.integrations import health
from app.integrations.base import (
    AdapterUnavailable,
    FoundProfile,
    IntegrationState,
    LookupRequest,
    LookupResult,
    PermanentAdapterError,
    PlatformAdapter,
    ProfileRef,
    TransientAdapterError,
)
from app.integrations.links import urls_in
from app.integrations.platforms import _split
from app.integrations.registry import register
from app.models.enums import IntegrationStatus, Platform

logger = logging.getLogger("profilefinder.integrations.youtube")

API_BASE = "https://www.googleapis.com/youtube/v3"
# A long-lived public channel (Google for Developers) used to prove the key works: 1 quota unit.
HEALTH_CHANNEL_ID = "UC_x5XG1OV2P6uZZ5FSM9Ttw"
# Re-check a healthy key hourly; retry a failing one sooner.
RECHECK_OK_SECONDS = 3600
RECHECK_FAILED_SECONDS = 300

EVIDENCE_API_MATCH = "official_api_match"
SOURCE = "youtube_data_api"

_QUOTA = {"quotaExceeded", "dailyLimitExceeded"}
_RATE = {"rateLimitExceeded", "userRateLimitExceeded", "RATE_LIMIT_EXCEEDED"}
_BAD_KEY = {"keyInvalid", "API_KEY_INVALID", "keyExpired", "API_KEY_EXPIRED"}
_NOT_ENABLED = {"accessNotConfigured", "SERVICE_DISABLED"}
_RESTRICTED = {"ipRefererBlocked", "forbidden", "API_KEY_SERVICE_BLOCKED", "API_KEY_IP_ADDRESS_BLOCKED"}

REASON_NO_KEY = (
    "Channel lookup uses the official YouTube Data API v3 and needs an API key (YOUTUBE_API_KEY). None is configured."
)
REASON_UNCHECKED = (
    "A YouTube API key is configured but has not been verified yet. Lookups start once it passes a check."
)
REASON_OK = "Channels are looked up by handle through the official YouTube Data API v3 (public channel data only)."
REASON_QUOTA = "The daily YouTube API quota is used up. Lookups resume after it resets (midnight Pacific time)."
REASON_BAD_KEY = "The configured YouTube API key was rejected by Google. It needs to be replaced."
REASON_NOT_ENABLED = "The YouTube Data API v3 is not enabled for the configured key's Google Cloud project."
REASON_RESTRICTED = "The configured YouTube API key is restricted and does not allow requests from this server."
REASON_UNREACHABLE = "The YouTube Data API could not be reached during the last check."


def http_client(settings: Settings) -> httpx.Client:
    """Replaced in tests. Only ever used for the fixed Google API host."""
    return httpx.Client(timeout=settings.youtube_api_timeout_seconds, follow_redirects=False)


class YouTubeAPIError(Exception):
    def __init__(self, status: int, reasons: set[str]) -> None:
        super().__init__(f"YouTube API error {status}: {sorted(reasons)}")
        self.status = status
        self.reasons = reasons

    def classify(self) -> tuple[str, bool]:
        """``(user-facing reason, temporary?)``"""
        if self.reasons & _QUOTA:
            return REASON_QUOTA, True
        if self.reasons & _BAD_KEY or (self.status == 400 and "badRequest" in self.reasons):
            return REASON_BAD_KEY, False
        if self.reasons & _NOT_ENABLED:
            return REASON_NOT_ENABLED, False
        if self.reasons & _RESTRICTED:
            return REASON_RESTRICTED, False
        return REASON_UNREACHABLE, True

    @property
    def transient(self) -> bool:
        return self.status >= 500 or self.status == 429 or bool(self.reasons & _RATE)


def _reasons(res: httpx.Response) -> set[str]:
    try:
        err = res.json().get("error") or {}
    except ValueError:
        return set()
    found = {e.get("reason") for e in err.get("errors") or [] if isinstance(e, dict)}
    found |= {d.get("reason") for d in err.get("details") or [] if isinstance(d, dict)}
    return {r for r in found if r}


def api_get(client: httpx.Client, key: str, path: str, params: dict) -> dict:
    res = client.get(f"{API_BASE}/{path}", params=params, headers={"X-Goog-Api-Key": key, "Accept": "application/json"})
    if res.status_code != 200:
        raise YouTubeAPIError(res.status_code, _reasons(res))
    return res.json()


@register
class YouTubeAdapter(PlatformAdapter):
    platform = Platform.YOUTUBE
    display_name = "YouTube"
    docs_url = "https://developers.google.com/youtube/v3"
    supports_oauth = True
    supports_public_lookup = True

    hosts = ("youtube.com",)
    _handle = re.compile(r"^@([A-Za-z0-9._\-]{3,30})$")
    _channel = re.compile(r"^UC[A-Za-z0-9_\-]{22}$")
    _legacy = re.compile(r"^[A-Za-z0-9._\-]{1,100}$")

    # ------------------------------------------------------------------ profile URLs
    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or parsed[0] not in self.hosts or not parsed[1]:
            return None
        segments = parsed[1]
        m = self._handle.match(segments[0])
        if m:
            return ProfileRef(self.platform, "@" + m.group(1), f"https://www.youtube.com/@{m.group(1).lower()}")
        if len(segments) < 2:
            return None
        kind, value = segments[0].lower(), segments[1]
        if kind == "channel" and self._channel.match(value):
            return ProfileRef(self.platform, value, f"https://www.youtube.com/channel/{value}")
        if kind in ("c", "user") and self._legacy.match(value):
            return ProfileRef(self.platform, value, f"https://www.youtube.com/{kind}/{value.lower()}")
        return None

    def account_url(self, external_id: str | None) -> str | None:
        if external_id and self._channel.match(external_id):
            return f"https://www.youtube.com/channel/{external_id}"
        return None

    # ------------------------------------------------------------------ status
    def state(self, settings: Settings) -> IntegrationState:
        if not settings.youtube_api_key:
            return IntegrationState(IntegrationStatus.NOT_CONFIGURED, REASON_NO_KEY)
        rec = health.get(self.platform.value)
        if rec is None:
            return IntegrationState(IntegrationStatus.DEGRADED, REASON_UNCHECKED)
        if rec.ok:
            return IntegrationState(IntegrationStatus.AVAILABLE, REASON_OK)
        status = IntegrationStatus.DEGRADED if rec.temporary else IntegrationStatus.NOT_CONFIGURED
        return IntegrationState(status, rec.reason)

    def check_health(self, settings: Settings) -> health.HealthRecord | None:
        """One real request with the configured key. ``None`` when no key is configured."""
        key = settings.youtube_api_key
        if not key:
            return None
        try:
            with http_client(settings) as client:
                body = api_get(client, key, "channels", {"part": "id", "id": HEALTH_CHANNEL_ID})
        except YouTubeAPIError as exc:
            reason, temporary = exc.classify()
            logger.warning("YouTube API health check failed: %s", exc)
            return health.record(self.platform.value, ok=False, reason=reason, temporary=temporary)
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("YouTube API health check failed: %s", type(exc).__name__)
            return health.record(self.platform.value, ok=False, reason=REASON_UNREACHABLE, temporary=True)
        if not isinstance(body.get("items"), list):
            return health.record(self.platform.value, ok=False, reason=REASON_UNREACHABLE, temporary=True)
        return health.record(self.platform.value, ok=True)

    def prepare(self, settings: Settings) -> None:
        """Before a job: (re-)check the key if the last result is missing or stale."""
        if not settings.youtube_api_key:
            return
        rec = health.get(self.platform.value)
        limit = RECHECK_OK_SECONDS if rec is not None and rec.ok else RECHECK_FAILED_SECONDS
        if rec is None or rec.age > limit:
            self.check_health(settings)

    # ------------------------------------------------------------------ lookup
    def lookup(self, request: LookupRequest, fetcher, settings: Settings) -> LookupResult:  # noqa: ARG002
        state = self.state(settings)
        if not state.available:
            raise AdapterUnavailable(state.reason)
        handles = list(dict.fromkeys(u.strip().lstrip("@").lower() for u in request.usernames if u.strip()))
        if not handles:
            raise AdapterUnavailable("No usernames were given, so there is no YouTube handle to look up.")

        result = LookupResult()
        missing: list[str] = []
        invalid: list[str] = []
        with http_client(settings) as client:
            for handle in handles:
                if not self._handle.match("@" + handle):
                    invalid.append(handle)
                    continue
                try:
                    body = api_get(
                        client, settings.youtube_api_key, "channels", {"part": "snippet", "forHandle": "@" + handle}
                    )
                except YouTubeAPIError as exc:
                    self._raise(exc)
                except httpx.TimeoutException as exc:
                    raise TransientAdapterError("YouTube did not respond in time", code="timeout") from exc
                except (httpx.HTTPError, ValueError) as exc:
                    raise TransientAdapterError("YouTube could not be reached", code="unreachable") from exc
                found = self._profile(handle, body)
                if found is None:
                    missing.append("@" + handle)
                else:
                    result.profiles.append(found)

        if missing:
            result.notes.append(f"No YouTube channel has the handle {', '.join(missing)}.")
        if invalid:
            result.notes.append(
                f"Not checked: {', '.join(invalid)} (YouTube handles are 3–30 letters, digits, '.', '_' or '-')."
            )
        return result

    def _profile(self, handle: str, body: dict) -> FoundProfile | None:
        items = body.get("items") or []
        if not items:
            return None
        channel = items[0]
        channel_id = channel.get("id")
        snippet = channel.get("snippet") or {}
        custom = (snippet.get("customUrl") or "").strip()
        ref = None
        if custom.startswith("@"):
            ref = self.match_profile_url(f"https://www.youtube.com/{custom}")
        if ref is None and isinstance(channel_id, str) and self._channel.match(channel_id):
            ref = ProfileRef(self.platform, channel_id, f"https://www.youtube.com/channel/{channel_id}")
        if ref is None:
            ref = ProfileRef(self.platform, "@" + handle, f"https://www.youtube.com/@{handle}")
        channel_url = self.account_url(channel_id if isinstance(channel_id, str) else None)
        return FoundProfile(
            ref=ref,
            source=SOURCE,
            evidence_type=EVIDENCE_API_MATCH,
            source_url=None,
            description=f"The official YouTube API returned a channel with the handle @{handle}",
            display_name=(snippet.get("title") or None),
            # Kept for cross-link analysis: the channel id and links its owner published.
            details={"channel_id": channel_id, "links": list(urls_in(snippet.get("description"), limit=20))},
            aliases=(channel_url,) if channel_url and channel_url != ref.url else (),
        )

    def _raise(self, exc: YouTubeAPIError) -> None:
        if exc.transient:
            raise TransientAdapterError("YouTube is busy; trying again shortly", code="rate_limited") from exc
        reason, temporary = exc.classify()
        # Record it so the status shown everywhere reflects the problem immediately.
        health.record(self.platform.value, ok=False, reason=reason, temporary=temporary)
        logger.warning("YouTube lookup failed: %s", exc)
        raise PermanentAdapterError(reason, code="youtube_api") from exc
