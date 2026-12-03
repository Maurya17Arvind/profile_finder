"""Adapter registry. Adapters register themselves; the orchestrator looks them up here."""

from __future__ import annotations

from app.integrations.base import PlatformAdapter, ProfileRef
from app.models.enums import Platform

_ADAPTERS: dict[Platform, PlatformAdapter] = {}


def register(cls: type[PlatformAdapter]) -> type[PlatformAdapter]:
    if cls.platform in _ADAPTERS:
        raise RuntimeError(f"An adapter for {cls.platform} is already registered")
    _ADAPTERS[cls.platform] = cls()
    return cls


def get_adapter(platform: Platform) -> PlatformAdapter:
    try:
        return _ADAPTERS[platform]
    except KeyError:
        raise LookupError(f"No adapter registered for {platform}") from None


def all_adapters() -> list[PlatformAdapter]:
    return list(_ADAPTERS.values())


def social_adapters() -> list[PlatformAdapter]:
    """Adapters for selectable social platforms (excludes identifier sources such as websites)."""
    return [a for a in _ADAPTERS.values() if a.platform != Platform.WEBSITE]


def identify_profile_url(url: str) -> ProfileRef | None:
    """Classify a URL as a profile on any registered platform, or ``None``."""
    for adapter in social_adapters():
        ref = adapter.match_profile_url(url)
        if ref is not None:
            return ref
    return None
