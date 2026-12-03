"""The user's own website: a source the user supplied and controls.

Reads **one page**, the address the user gave, and reports the social profiles it links to.
It never follows those links and never reads the social platforms themselves.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from app.core.config import Settings
from app.integrations.base import (
    FoundProfile,
    IntegrationState,
    LookupRequest,
    LookupResult,
    PermanentAdapterError,
    PlatformAdapter,
    TransientAdapterError,
)
from app.integrations.links import extract_links
from app.integrations.registry import identify_profile_url, register
from app.integrations.safe_http import SafeFetcher
from app.models.enums import IntegrationStatus, Platform

EVIDENCE_WEBSITE_LINK = "website_link"


@register
class WebsiteAdapter(PlatformAdapter):
    platform = Platform.WEBSITE
    display_name = "Your website"
    supports_public_lookup = True

    def state(self, settings: Settings) -> IntegrationState:  # noqa: ARG002
        return IntegrationState(
            IntegrationStatus.AVAILABLE,
            "Reads the single page you provide (respecting its robots.txt) and lists the profiles it links to.",
        )

    def lookup(self, request: LookupRequest, fetcher: SafeFetcher, settings: Settings) -> LookupResult:  # noqa: ARG002
        if not request.website_url:
            return LookupResult()
        url = request.website_url
        host = urlsplit(url).hostname or url
        if not fetcher.allowed_by_robots(url):
            raise PermanentAdapterError(
                f"The robots.txt of {host} does not allow automated access, so the page was not read.",
                code="robots_disallowed",
            )
        page = fetcher.get(url)
        if page.status_code >= 500 or page.status_code == 429:
            raise TransientAdapterError(f"{host} returned an error ({page.status_code})", code="http_error")
        if page.status_code >= 400:
            raise PermanentAdapterError(f"{host} returned {page.status_code}", code="http_error")
        if page.content_type not in ("text/html", "application/xhtml+xml"):
            raise PermanentAdapterError(f"{host} did not return a web page", code="not_html")

        result = LookupResult()
        seen: set[str] = set()
        ignored = 0
        for link in extract_links(page.text, page.url):
            ref = identify_profile_url(link.url)
            if ref is None or ref.url in seen:
                continue
            if ref.platform not in request.platforms:
                ignored += 1
                continue
            seen.add(ref.url)
            result.profiles.append(
                FoundProfile(
                    ref=ref,
                    source="website",
                    evidence_type=EVIDENCE_WEBSITE_LINK,
                    source_url=page.url,
                    description=f"Linked from your website {urlsplit(page.url).hostname}"
                    + (' with rel="me"' if link.rel_me else ""),
                    details={"linked_url": link.url, "rel_me": link.rel_me},
                )
            )
        if ignored:
            result.notes.append(
                f"{ignored} link(s) to platforms you did not select or consent to were ignored and not stored."
            )
        if page.truncated:
            result.notes.append("The page was very large; only its first part was read.")
        return result
