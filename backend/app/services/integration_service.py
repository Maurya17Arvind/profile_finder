"""Integration status: what each adapter can actually do right now."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations import all_adapters
from app.integrations.base import PlatformAdapter
from app.integrations.oauth import get_provider
from app.integrations.safe_http import BOT_TOKEN, SafeFetcher
from app.models import PlatformIntegration
from app.models.enums import Platform
from app.schemas.integration import IntegrationOut

logger = logging.getLogger("profilefinder.integrations")


def make_fetcher(settings: Settings | None = None) -> SafeFetcher:
    settings = settings or get_settings()
    return SafeFetcher(
        user_agent=f"{BOT_TOKEN}/1.0 (+{settings.frontend_url.rstrip('/')}/about/bot)",
        timeout=settings.discovery_fetch_timeout_seconds,
        max_bytes=settings.discovery_fetch_max_bytes,
    )


def describe(adapter: PlatformAdapter, settings: Settings) -> IntegrationOut:
    state = adapter.state(settings)
    provider = get_provider(adapter.platform)
    connectable = provider is not None and provider.credentials(settings) is not None
    return IntegrationOut(
        platform=adapter.platform,
        display_name=adapter.display_name,
        status=state.status,
        reason=state.reason,
        lookup_available=state.available,
        supports_oauth=adapter.supports_oauth,
        supports_public_lookup=adapter.supports_public_lookup,
        # Links to this platform published on the user's own website are always recognised.
        link_detection=adapter.platform != Platform.WEBSITE,
        docs_url=adapter.docs_url,
        connect_available=connectable,
        connect_reads=provider.reads if connectable else None,
        connect_note=provider.note if connectable else None,
    )


def list_integrations(settings: Settings | None = None) -> list[IntegrationOut]:
    settings = settings or get_settings()
    order = list(Platform)
    return [describe(a, settings) for a in sorted(all_adapters(), key=lambda a: order.index(a.platform))]


def sync_integrations(db: Session, settings: Settings | None = None) -> int:
    """Re-check every adapter that has credentials, then mirror the status into
    ``platform_integrations`` (read by the admin dashboard). Runs hourly in the scheduler."""
    settings = settings or get_settings()
    for adapter in all_adapters():
        try:
            adapter.check_health(settings)
        except Exception:  # noqa: BLE001 — one platform's check must not stop the others
            logger.exception("Health check for %s failed", adapter.display_name)
    rows = {row.platform: row for row in db.scalars(select(PlatformIntegration))}
    now = datetime.now(UTC)
    for info in list_integrations(settings):
        row = rows.get(info.platform) or PlatformIntegration(platform=info.platform)
        row.display_name = info.display_name
        row.status = info.status
        row.status_reason = info.reason
        row.supports_oauth = info.supports_oauth
        row.supports_public_lookup = info.supports_public_lookup
        row.docs_url = info.docs_url
        row.last_checked_at = now
        db.add(row)
    db.flush()
    return len(rows)
