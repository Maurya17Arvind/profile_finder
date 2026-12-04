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
    # True when users can connect their own account through the platform's official sign-in.
    connect_available: bool = False
    # What connecting reads, and any limitation, when connecting is offered.
    connect_reads: str | None = None
    connect_note: str | None = None
