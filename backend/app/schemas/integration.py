from pydantic import BaseModel

from app.models.enums import IntegrationStatus, Platform


class IntegrationOut(BaseModel):
    platform: Platform
    display_name: str
    status: IntegrationStatus
    reason: str
    # True only when the platform's official API can be used for lookups right now.
    lookup_available: bool
    supports_oauth: bool
    supports_public_lookup: bool
    # True when links to this platform on the user's own website are recognised.
    link_detection: bool
    docs_url: str | None
