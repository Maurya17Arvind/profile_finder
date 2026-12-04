"""Platform adapters. Importing this package registers every adapter."""

from app.integrations import platforms, website, youtube  # noqa: F401  (registration side effects)
from app.integrations.registry import all_adapters, get_adapter, identify_profile_url, social_adapters

__all__ = ["all_adapters", "get_adapter", "identify_profile_url", "social_adapters"]
