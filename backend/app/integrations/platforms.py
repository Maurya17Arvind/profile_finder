"""Adapters for the supported social platforms.

None of these platforms offers an approved public "find this person" API, so every
adapter reports its actual access requirement. Lookups through official APIs (YouTube Data
API, OAuth sign-in) arrive in Phase 3 and will flip the status only once they have been
tested with approved credentials.

Profile-URL recognition works without any platform access: it only classifies links the
user has published on sources they control, such as their own website.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from app.core.config import Settings
from app.integrations.base import IntegrationState, PlatformAdapter, ProfileRef
from app.integrations.registry import register
from app.models.enums import IntegrationStatus, Platform

_STRIP_PREFIXES = ("www.", "m.", "mobile.", "web.")


def _split(url: str) -> tuple[str, list[str], dict[str, list[str]]] | None:
    """Return ``(host, path_segments, query)`` for an http(s) URL, else ``None``."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname.lower().rstrip(".")
    for prefix in _STRIP_PREFIXES:
        if host.startswith(prefix):
            host = host[len(prefix) :]
            break
    segments = [s for s in parts.path.split("/") if s]
    return host, segments, parse_qs(parts.query)


class _StatusOnlyAdapter(PlatformAdapter):
    """A platform whose API access is not (yet) available. ``status`` and ``reason`` are
    class attributes so the real requirement is documented right next to the adapter."""

    status: IntegrationStatus
    reason: str
    hosts: tuple[str, ...] = ()

    def state(self, settings: Settings) -> IntegrationState:  # noqa: ARG002
        return IntegrationState(self.status, self.reason)

    def _host_ok(self, host: str) -> bool:
        return host in self.hosts


# --------------------------------------------------------------------------- Instagram
@register
class InstagramAdapter(_StatusOnlyAdapter):
    platform = Platform.INSTAGRAM
    display_name = "Instagram"
    docs_url = "https://developers.facebook.com/docs/instagram-platform"
    supports_oauth = True
    status = IntegrationStatus.REQUIRES_APPROVAL
    reason = (
        "Instagram has no public profile search API. An account can only be read after its owner signs in "
        "with Instagram, which requires Meta App Review."
    )
    hosts = ("instagram.com", "instagr.am")
    _reserved = {"p", "reel", "reels", "explore", "accounts", "stories", "direct", "tv", "about", "legal", "developer"}
    _user = re.compile(r"^[A-Za-z0-9._]{1,30}$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or not parsed[1]:
            return None
        name = parsed[1][0]
        if name.lower() in self._reserved or not self._user.match(name):
            return None
        return ProfileRef(self.platform, name, f"https://www.instagram.com/{name.lower()}/")


# --------------------------------------------------------------------------- Facebook
@register
class FacebookAdapter(_StatusOnlyAdapter):
    platform = Platform.FACEBOOK
    display_name = "Facebook"
    docs_url = "https://developers.facebook.com/docs/facebook-login"
    supports_oauth = True
    status = IntegrationStatus.REQUIRES_APPROVAL
    reason = (
        "Facebook offers no public people-search API. A profile link is only available after the owner signs "
        "in with Facebook Login and Meta approves the user_link permission."
    )
    hosts = ("facebook.com", "fb.com", "fb.me")
    _reserved = {
        "sharer", "sharer.php", "share", "share.php", "dialog", "plugins", "groups", "events", "pages", "watch",
        "login", "login.php", "help", "policies", "privacy", "hashtag", "story.php", "photo.php", "marketplace",
        "gaming", "business", "ads", "home.php", "l.php", "tr",
    }  # fmt: skip
    _user = re.compile(r"^[A-Za-z0-9.]{5,50}$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or not parsed[1]:
            return None
        _, segments, query = parsed
        if segments[0].lower() == "profile.php":
            ids = query.get("id", [])
            if ids and ids[0].isdigit():
                return ProfileRef(self.platform, ids[0], f"https://www.facebook.com/profile.php?id={ids[0]}")
            return None
        if segments[0] == "people" and len(segments) >= 3 and segments[2].isdigit():
            return ProfileRef(self.platform, segments[2], f"https://www.facebook.com/profile.php?id={segments[2]}")
        name = segments[0]
        if name.lower() in self._reserved or not self._user.match(name) or len(segments) > 1:
            return None
        return ProfileRef(self.platform, name, f"https://www.facebook.com/{name.lower()}")


# --------------------------------------------------------------------------- Threads
@register
class ThreadsAdapter(_StatusOnlyAdapter):
    platform = Platform.THREADS
    display_name = "Threads"
    docs_url = "https://developers.facebook.com/docs/threads"
    supports_oauth = True
    status = IntegrationStatus.REQUIRES_APPROVAL
    reason = (
        "The Threads API reads an account only after its owner authorises the app. Looking up other public "
        "profiles needs Meta's profile-discovery permission and App Review."
    )
    hosts = ("threads.net", "threads.com")
    _user = re.compile(r"^@([A-Za-z0-9._]{1,30})$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or len(parsed[1]) != 1:
            return None
        m = self._user.match(parsed[1][0])
        if not m:
            return None
        return ProfileRef(self.platform, m.group(1), f"https://www.threads.com/@{m.group(1).lower()}")


# --------------------------------------------------------------------------- LinkedIn
@register
class LinkedInAdapter(_StatusOnlyAdapter):
    platform = Platform.LINKEDIN
    display_name = "LinkedIn"
    docs_url = "https://learn.microsoft.com/en-us/linkedin/"
    supports_oauth = True
    status = IntegrationStatus.REQUIRES_APPROVAL
    reason = (
        "LinkedIn has no public profile lookup API. Sign In with LinkedIn returns only the signed-in member; "
        "wider access requires LinkedIn partner approval."
    )
    _slug = re.compile(r"^[A-Za-z0-9\-_%]{3,100}$")

    def _host_ok(self, host: str) -> bool:
        return host == "linkedin.com" or host.endswith(".linkedin.com")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or len(parsed[1]) < 2 or parsed[1][0].lower() != "in":
            return None
        slug = parsed[1][1]
        if not self._slug.match(slug):
            return None
        return ProfileRef(self.platform, slug, f"https://www.linkedin.com/in/{slug.lower()}/")


# --------------------------------------------------------------------------- TikTok
@register
class TikTokAdapter(_StatusOnlyAdapter):
    platform = Platform.TIKTOK
    display_name = "TikTok"
    docs_url = "https://developers.tiktok.com/"
    supports_oauth = True
    status = IntegrationStatus.REQUIRES_APPROVAL
    reason = (
        "TikTok's Login Kit and Display API need an approved developer app and the owner's authorisation. "
        "There is no public username lookup for commercial apps."
    )
    hosts = ("tiktok.com",)
    _user = re.compile(r"^@([A-Za-z0-9._]{2,24})$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or not parsed[1]:
            return None
        m = self._user.match(parsed[1][0])
        if not m or len(parsed[1]) > 1:
            return None
        return ProfileRef(self.platform, m.group(1), f"https://www.tiktok.com/@{m.group(1).lower()}")


# --------------------------------------------------------------------------- YouTube
@register
class YouTubeAdapter(_StatusOnlyAdapter):
    platform = Platform.YOUTUBE
    display_name = "YouTube"
    docs_url = "https://developers.google.com/youtube/v3"
    supports_oauth = True
    supports_public_lookup = True
    status = IntegrationStatus.NOT_CONFIGURED
    reason = (
        "Channel lookup will use the official YouTube Data API v3. It needs an API key and is not set up yet "
        "(planned for Phase 3)."
    )
    hosts = ("youtube.com",)
    _handle = re.compile(r"^@([A-Za-z0-9._\-]{3,30})$")
    _channel = re.compile(r"^UC[A-Za-z0-9_\-]{22}$")
    _legacy = re.compile(r"^[A-Za-z0-9._\-]{1,100}$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or not parsed[1]:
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


# --------------------------------------------------------------------------- X
@register
class XAdapter(_StatusOnlyAdapter):
    platform = Platform.X
    display_name = "X (Twitter)"
    docs_url = "https://developer.x.com/en/docs"
    supports_oauth = True
    status = IntegrationStatus.NOT_CONFIGURED
    reason = "User lookup on the X API v2 needs a paid access tier and a bearer token. None is configured."
    hosts = ("x.com", "twitter.com")
    _reserved = {
        "intent", "share", "home", "i", "hashtag", "search", "explore", "settings", "login", "signup",
        "messages", "notifications", "tos", "privacy", "compose",
    }  # fmt: skip
    _user = re.compile(r"^[A-Za-z0-9_]{1,15}$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or not parsed[1]:
            return None
        name = parsed[1][0]
        if name.lower() in self._reserved or not self._user.match(name):
            return None
        return ProfileRef(self.platform, name, f"https://x.com/{name.lower()}")


# --------------------------------------------------------------------------- Reddit
@register
class RedditAdapter(_StatusOnlyAdapter):
    platform = Platform.REDDIT
    display_name = "Reddit"
    docs_url = "https://www.reddit.com/dev/api/"
    supports_oauth = True
    status = IntegrationStatus.NOT_CONFIGURED
    reason = (
        "Reddit's Data API needs a registered app and acceptance of its commercial terms. "
        "No credentials are configured."
    )
    hosts = ("reddit.com", "old.reddit.com", "new.reddit.com")
    _user = re.compile(r"^[A-Za-z0-9_\-]{3,20}$")

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or len(parsed[1]) < 2:
            return None
        if parsed[1][0].lower() not in ("u", "user") or not self._user.match(parsed[1][1]):
            return None
        name = parsed[1][1]
        return ProfileRef(self.platform, name, f"https://www.reddit.com/user/{name.lower()}/")


# --------------------------------------------------------------------------- Pinterest
@register
class PinterestAdapter(_StatusOnlyAdapter):
    platform = Platform.PINTEREST
    display_name = "Pinterest"
    docs_url = "https://developers.pinterest.com/"
    supports_oauth = True
    status = IntegrationStatus.REQUIRES_APPROVAL
    reason = (
        "The Pinterest API v5 only reads accounts that authorise the app, "
        "and the app itself needs Pinterest's approval."
    )
    _reserved = {"pin", "search", "ideas", "today", "business", "login", "_", "settings", "categories", "about"}
    _user = re.compile(r"^[A-Za-z0-9_]{3,30}$")
    _host = re.compile(
        r"^(?:[a-z]{2}\.)?pinterest\.(?:com|ca|co\.uk|com\.au|de|fr|es|it|jp|com\.mx|ie|nz|pt|at|ch|cl|ph|se|dk)$"
    )

    def _host_ok(self, host: str) -> bool:
        return bool(self._host.match(host))

    def match_profile_url(self, url: str) -> ProfileRef | None:
        parsed = _split(url)
        if not parsed or not self._host_ok(parsed[0]) or len(parsed[1]) != 1:
            return None
        name = parsed[1][0]
        if name.lower() in self._reserved or not self._user.match(name):
            return None
        return ProfileRef(self.platform, name, f"https://www.pinterest.com/{name.lower()}/")
