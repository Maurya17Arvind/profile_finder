"""Discovery Agent: turns a job's voluntarily supplied identifiers into an ordered plan of
steps, each run by one source:

1. the user's connected accounts (if they had any on the selected platforms when the job was
   created): verified identities and the links published on them;
2. the user's website: the profiles it links to;
3. each selected platform's official API.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations import get_adapter
from app.integrations.base import ConnectedIdentity, LookupRequest
from app.integrations.connected import ConnectedAccountsSource
from app.models import ConnectedAccount, DiscoveryJob
from app.models.enums import ConnectedAccountStatus, Platform

ACCOUNTS_STEP = "accounts"
WEBSITE_STEP = Platform.WEBSITE.value


def active_accounts(db: Session, user_id: uuid.UUID, platforms: list[str]) -> list[ConnectedAccount]:
    return list(
        db.scalars(
            select(ConnectedAccount).where(
                ConnectedAccount.user_id == user_id,
                ConnectedAccount.status == ConnectedAccountStatus.ACTIVE,
                ConnectedAccount.platform.in_([Platform(p) for p in platforms]),
            )
        )
    )


class DiscoveryAgent:
    def plan(self, job: DiscoveryJob) -> list[str]:
        steps = [ACCOUNTS_STEP] if ACCOUNTS_STEP in (job.progress or {}) else []
        if job.website_url:
            steps.append(WEBSITE_STEP)
        return steps + [p for p in job.platforms if p != WEBSITE_STEP]

    def adapter_for(self, step: str):
        if step == ACCOUNTS_STEP:
            return ConnectedAccountsSource()
        return get_adapter(Platform(step))

    def label_for(self, step: str) -> str:
        return self.adapter_for(step).display_name

    def request_for(self, db: Session, job: DiscoveryJob) -> LookupRequest:
        connected = tuple(
            ConnectedIdentity(
                platform=a.platform,
                username=a.username,
                display_name=a.display_name,
                profile_url=a.profile_url,
                links=tuple(a.links or ()),
                external_id=a.external_account_id,
            )
            for a in active_accounts(db, job.user_id, list(job.platforms))
        )
        return LookupRequest(
            subject_name=job.subject_name,
            usernames=tuple(job.usernames or ()),
            website_url=job.website_url,
            platforms=frozenset(Platform(p) for p in job.platforms),
            connected=connected,
        )
