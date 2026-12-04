"""OAuth 2.0 provider contract.

A provider describes one platform's *official* sign-in: where to send the user, how to
exchange the code, and how to read **only the signed-in account's own identity**. Providers
are only offered once the platform has issued client credentials, configured through the
environment, so nothing here works around a platform's approval process.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar

import httpx

from app.core.config import Settings
from app.models.enums import Platform


class OAuthError(Exception):
    """``code`` is passed to the frontend (``?oauth_error=``); never provider internals."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    refresh_token: str | None
    expires_in: int | None
    scopes: tuple[str, ...]


@dataclass(frozen=True)
class OAuthIdentity:
    external_id: str
    username: str | None
    display_name: str | None
    # Canonical profile URL, if the platform shares one (LinkedIn's OpenID Connect does not).
    profile_url: str | None
    # Links the owner published on the account (e.g. in a channel description).
    links: tuple[str, ...] = field(default_factory=tuple)


class OAuthProvider(ABC):
    platform: ClassVar[Platform]
    display_name: ClassVar[str]
    authorize_url: ClassVar[str]
    token_url: ClassVar[str]
    revoke_url: ClassVar[str | None] = None
    scopes: ClassVar[tuple[str, ...]]
    pkce: ClassVar[bool] = True
    # Shown to the user before they connect: exactly what is read.
    reads: ClassVar[str]
    # Limitations the user should know about.
    note: ClassVar[str | None] = None

    @abstractmethod
    def credentials(self, settings: Settings) -> tuple[str, str] | None:
        """``(client_id, client_secret)`` or ``None`` when the platform is not configured."""

    def authorize_params(self) -> dict[str, str]:
        return {}

    def exchange(
        self, client: httpx.Client, settings: Settings, code: str, redirect_uri: str, verifier: str
    ) -> TokenSet:
        creds = self.credentials(settings)
        if creds is None:
            raise OAuthError("not_configured")
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": creds[0],
            "client_secret": creds[1],
        }
        if self.pkce:
            data["code_verifier"] = verifier
        try:
            res = client.post(self.token_url, data=data, headers={"Accept": "application/json"})
        except httpx.HTTPError as exc:
            raise OAuthError("provider_unreachable") from exc
        if res.status_code != 200:
            raise OAuthError("exchange_failed")
        body = res.json()
        token = body.get("access_token")
        if not token:
            raise OAuthError("exchange_failed")
        scope = body.get("scope") or ""
        return TokenSet(
            access_token=token,
            refresh_token=body.get("refresh_token"),
            expires_in=int(body["expires_in"]) if body.get("expires_in") else None,
            scopes=tuple(s for s in scope.replace(",", " ").split() if s) or self.scopes,
        )

    @abstractmethod
    def identity(self, client: httpx.Client, token: TokenSet) -> OAuthIdentity:
        """Read the signed-in account's own identity. Must not read anyone else's data."""

    def revoke(self, client: httpx.Client, settings: Settings, access_token: str) -> None:  # noqa: ARG002
        if self.revoke_url:
            client.post(self.revoke_url, data={"token": access_token})


def get_json(client: httpx.Client, url: str, token: TokenSet, params: dict | None = None) -> dict:
    try:
        res = client.get(url, params=params, headers={"Authorization": f"Bearer {token.access_token}"})
    except httpx.HTTPError as exc:
        raise OAuthError("provider_unreachable") from exc
    if res.status_code != 200:
        raise OAuthError("identity_failed")
    return res.json()
