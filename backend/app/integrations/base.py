"""Contracts shared by every platform adapter.

An adapter knows three things about one platform:

* its **real integration status** (``state``): whether an approved, configured API is
  available, and if not, why;
* how to **recognise a profile URL** on that platform (``match_profile_url``), so links
  found in permitted sources (e.g. the user's own website) can be classified without
  contacting the platform at all;
* how to **look up** identifiers the user supplied (``lookup``), but only through the
  platform's official API. Adapters without approved access raise ``AdapterUnavailable``
  instead of guessing, scraping or fabricating results.

The orchestrator only talks to this interface, so new platforms are added by writing an
adapter and registering it, without touching the orchestrator.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

from app.models.enums import IntegrationStatus, Platform

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.integrations.safe_http import SafeFetcher


# --------------------------------------------------------------------------- errors
class AdapterError(Exception):
    """Base class. ``message`` is safe to show to the user."""

    code = "adapter_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class AdapterUnavailable(AdapterError):
    """The platform offers no approved access for this operation. Not a failure."""

    code = "unavailable"


class TransientAdapterError(AdapterError):
    """Worth retrying later (timeouts, 5xx, rate limits)."""

    code = "transient"

    def __init__(self, message: str, *, code: str | None = None, retry_after: float | None = None) -> None:
        super().__init__(message, code=code)
        self.retry_after = retry_after


class PermanentAdapterError(AdapterError):
    """Retrying will not help (bad input, 4xx, blocked by robots.txt, unsafe URL)."""

    code = "permanent"


# --------------------------------------------------------------------------- data
@dataclass(frozen=True)
class IntegrationState:
    status: IntegrationStatus
    reason: str

    @property
    def available(self) -> bool:
        return self.status == IntegrationStatus.AVAILABLE


@dataclass(frozen=True)
class ProfileRef:
    """A recognised profile URL in canonical form."""

    platform: Platform
    username: str
    url: str


@dataclass
class FoundProfile:
    """A profile that a permitted source actually links to or an official API returned."""

    ref: ProfileRef
    source: str
    evidence_type: str
    source_url: str | None
    description: str
    display_name: str | None = None
    details: dict = field(default_factory=dict)
    # Other canonical URLs of the same account (e.g. a YouTube channel's /channel/UC… address
    # next to its @handle), so the same account found two ways is merged into one profile.
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConnectedIdentity:
    """An account the user connected through official sign-in (no tokens)."""

    platform: Platform
    username: str | None
    display_name: str | None
    profile_url: str | None
    links: tuple[str, ...] = ()
    external_id: str | None = None


@dataclass(frozen=True)
class LookupRequest:
    subject_name: str
    usernames: tuple[str, ...]
    website_url: str | None
    # Platforms the job may report on: the user's selection, already checked against consent.
    platforms: frozenset[Platform]
    # The user's active connected accounts on those platforms.
    connected: tuple[ConnectedIdentity, ...] = ()


@dataclass
class LookupResult:
    profiles: list[FoundProfile] = field(default_factory=list)
    # Short, user-facing notes (e.g. "3 links to platforms outside your consent were ignored").
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- adapter
class PlatformAdapter(ABC):
    platform: ClassVar[Platform]
    display_name: ClassVar[str]
    docs_url: ClassVar[str | None] = None
    supports_oauth: ClassVar[bool] = False
    supports_public_lookup: ClassVar[bool] = False

    @abstractmethod
    def state(self, settings: Settings) -> IntegrationState:
        """The adapter's real status. Never report AVAILABLE without working, approved access."""

    def check_health(self, settings: Settings):  # noqa: ARG002
        """Make one real request with the configured credentials and record the result.
        Returns the ``HealthRecord``, or ``None`` when there is nothing to check."""
        return None

    def prepare(self, settings: Settings) -> None:  # noqa: B027 — optional hook
        """Called by the worker before a lookup, e.g. to re-check stale credentials."""

    def account_url(self, external_id: str | None) -> str | None:  # noqa: ARG002
        """The canonical URL addressing an account by its platform id, if the platform has one."""
        return None

    def match_profile_url(self, url: str) -> ProfileRef | None:  # noqa: ARG002
        """Return the canonical profile reference if ``url`` is a profile on this platform."""
        return None

    def lookup(self, request: LookupRequest, fetcher: SafeFetcher, settings: Settings) -> LookupResult:  # noqa: ARG002
        state = self.state(settings)
        raise AdapterUnavailable(state.reason)
