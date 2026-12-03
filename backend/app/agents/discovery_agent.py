"""Discovery Agent: turns a job's voluntarily supplied identifiers into an ordered plan of
steps. Each step runs one adapter: the user's website first (its links feed cross-linking),
then each selected platform."""

from __future__ import annotations

from app.integrations import get_adapter
from app.integrations.base import LookupRequest, PlatformAdapter
from app.models import DiscoveryJob
from app.models.enums import Platform

WEBSITE_STEP = Platform.WEBSITE.value


class DiscoveryAgent:
    def plan(self, job: DiscoveryJob) -> list[str]:
        steps = [WEBSITE_STEP] if job.website_url else []
        return steps + [p for p in job.platforms if p != WEBSITE_STEP]

    def adapter_for(self, step: str) -> PlatformAdapter:
        return get_adapter(Platform(step))

    def request_for(self, job: DiscoveryJob) -> LookupRequest:
        return LookupRequest(
            subject_name=job.subject_name,
            usernames=tuple(job.usernames or ()),
            website_url=job.website_url,
            platforms=frozenset(Platform(p) for p in job.platforms),
        )
