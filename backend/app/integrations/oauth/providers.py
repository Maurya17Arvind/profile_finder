"""Configured OAuth providers. Add a provider by subclassing ``OAuthProvider`` and
decorating it with ``@register_provider``."""

from __future__ import annotations

import re

import httpx

from app.core.config import Settings
from app.integrations.oauth.base import OAuthError, OAuthIdentity, OAuthProvider, TokenSet, get_json
from app.integrations.registry import get_adapter
from app.models.enums import Platform

_PROVIDERS: dict[Platform, OAuthProvider] = {}
_URL = re.compile(r"https?://[^\s<>\"')\]]+")


def register_provider(cls: type[OAuthProvider]) -> type[OAuthProvider]:
    _PROVIDERS[cls.platform] = cls()
    return cls


def get_provider(platform: Platform) -> OAuthProvider | None:
    return _PROVIDERS.get(platform)


def all_providers() -> list[OAuthProvider]:
    return list(_PROVIDERS.values())


def urls_in(text: str | None, limit: int = 50) -> tuple[str, ...]:
    found = [m.group(0).rstrip(".,;:!?") for m in _URL.finditer(text or "")]
    return tuple(dict.fromkeys(found))[:limit]


@register_provider
class YouTubeOAuth(OAuthProvider):
    """Google sign-in with the read-only YouTube scope. Reads the user's own channel only
    (``channels?mine=true``): id, handle, title and the links in its description."""

    platform = Platform.YOUTUBE
    display_name = "YouTube"
    authorize_url = "https://accounts.google.com/o/oauth2/v2/auth"
    token_url = "https://oauth2.googleapis.com/token"  # noqa: S105 — public endpoint, not a secret
    revoke_url = "https://oauth2.googleapis.com/revoke"
    scopes = ("https://www.googleapis.com/auth/youtube.readonly",)
    reads = "Your own channel's name, handle and the links in its description. Read-only."

    def credentials(self, settings: Settings) -> tuple[str, str] | None:
        if settings.google_client_id and settings.google_client_secret:
            return settings.google_client_id, settings.google_client_secret
        return None

    def authorize_params(self) -> dict[str, str]:
        # One-time identity check: no offline access (no refresh token is requested).
        return {"include_granted_scopes": "false", "prompt": "select_account"}

    def identity(self, client: httpx.Client, token: TokenSet) -> OAuthIdentity:
        data = get_json(
            client,
            "https://www.googleapis.com/youtube/v3/channels",
            token,
            {"part": "snippet", "mine": "true", "maxResults": "1"},
        )
        items = data.get("items") or []
        if not items:
            raise OAuthError("no_channel", "This Google account has no YouTube channel")
        channel = items[0]
        snippet = channel.get("snippet") or {}
        handle = snippet.get("customUrl")  # e.g. "@janevlogs"
        adapter = get_adapter(Platform.YOUTUBE)
        ref = adapter.match_profile_url(f"https://www.youtube.com/{handle}") if handle else None
        ref = ref or adapter.match_profile_url(f"https://www.youtube.com/channel/{channel['id']}")
        return OAuthIdentity(
            external_id=channel["id"],
            username=handle,
            display_name=snippet.get("title"),
            profile_url=ref.url if ref else None,
            links=urls_in(snippet.get("description")),
        )


@register_provider
class LinkedInOAuth(OAuthProvider):
    """Sign In with LinkedIn using OpenID Connect (``openid profile``)."""

    platform = Platform.LINKEDIN
    display_name = "LinkedIn"
    authorize_url = "https://www.linkedin.com/oauth/v2/authorization"
    token_url = "https://www.linkedin.com/oauth/v2/accessToken"  # noqa: S105 — public endpoint
    scopes = ("openid", "profile")
    pkce = False  # confidential web client; LinkedIn's PKCE support is for native apps
    reads = "Your name and LinkedIn member ID. Nothing else."
    note = (
        "LinkedIn does not share your profile address through sign-in, so a connected LinkedIn account proves "
        "the account is yours but cannot be matched to a LinkedIn link found elsewhere."
    )

    def credentials(self, settings: Settings) -> tuple[str, str] | None:
        if settings.linkedin_client_id and settings.linkedin_client_secret:
            return settings.linkedin_client_id, settings.linkedin_client_secret
        return None

    def identity(self, client: httpx.Client, token: TokenSet) -> OAuthIdentity:
        data = get_json(client, "https://api.linkedin.com/v2/userinfo", token)
        if not data.get("sub"):
            raise OAuthError("identity_failed")
        return OAuthIdentity(external_id=data["sub"], username=None, display_name=data.get("name"), profile_url=None)

    def revoke(self, client: httpx.Client, settings: Settings, access_token: str) -> None:
        creds = self.credentials(settings)
        if creds:
            client.post(
                "https://www.linkedin.com/oauth/v2/revoke",
                data={"token": access_token, "client_id": creds[0], "client_secret": creds[1]},
            )
