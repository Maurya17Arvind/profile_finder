"""Cross-Link Agent: merges what every source found into one profile per canonical URL,
attaching each piece of evidence once. Re-running a step (after a retry or a redelivered
task) therefore never creates duplicates."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.base import FoundProfile
from app.models import DiscoveredProfile, DiscoveryJob, ProfileEvidence


class CrossLinkAgent:
    def merge(self, db: Session, job: DiscoveryJob, found: list[FoundProfile]) -> int:
        """Persist ``found`` into the job. Returns the number of new profiles."""
        existing = {
            p.normalized_url: p for p in db.scalars(select(DiscoveredProfile).where(DiscoveredProfile.job_id == job.id))
        }
        created = 0
        for item in found:
            profile = existing.get(item.ref.url)
            if profile is None:
                profile = DiscoveredProfile(
                    job_id=job.id,
                    user_id=job.user_id,
                    platform=item.ref.platform,
                    username=item.ref.username,
                    profile_url=item.ref.url,
                    normalized_url=item.ref.url,
                    display_name=item.display_name,
                    source=item.source,
                    extra={"sources": [item.source]},
                )
                db.add(profile)
                db.flush()
                existing[item.ref.url] = profile
                created += 1
            elif item.source not in profile.extra.get("sources", []):
                profile.extra = {**profile.extra, "sources": [*profile.extra.get("sources", []), item.source]}

            have = {
                (e.evidence_type, e.source_url)
                for e in db.scalars(select(ProfileEvidence).where(ProfileEvidence.profile_id == profile.id))
            }
            if (item.evidence_type, item.source_url) not in have:
                db.add(
                    ProfileEvidence(
                        profile_id=profile.id,
                        user_id=job.user_id,
                        evidence_type=item.evidence_type,
                        source_url=item.source_url,
                        description=item.description,
                        details=item.details,
                    )
                )
        db.flush()
        return created
