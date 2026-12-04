"""Cross-Link Agent.

``merge`` (after each step) folds what every source found into one profile per account,
attaching each piece of evidence once. An account found under two addresses (a YouTube
channel's ``/channel/UC…`` URL and its ``@handle``) is recognised through its aliases.
Re-running a step therefore never creates duplicates.

``analyze`` (after all steps) compares the links between the user's website and the profiles:

* the website links to a profile **and** that profile links back to the website →
  ``reciprocal_link`` (strong: both sides point at each other);
* a profile links to the website but the website does not link to it →
  ``backlink_to_website``, recorded as supporting evidence only, because anyone can link
  to someone else's website.

It reads nothing over the network: only links the sources already returned.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.base import FoundProfile
from app.models import DiscoveredProfile, DiscoveryJob, ProfileEvidence

EVIDENCE_WEBSITE_LINK = "website_link"
EVIDENCE_RECIPROCAL = "reciprocal_link"
EVIDENCE_BACKLINK = "backlink_to_website"


def site_host(url: str | None) -> str | None:
    """Lower-cased host without ``www.``, or ``None`` for anything but an http(s) URL."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname.lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


def same_site(link: str, website_host: str) -> bool:
    """``link`` points at the website or one of its subdomains (blog.jane.example)."""
    host = site_host(link)
    return host is not None and (host == website_host or host.endswith("." + website_host))


def aliases_of(profile: DiscoveredProfile) -> list[str]:
    return list((profile.extra or {}).get("aliases", []))


def usernames_of(profile: DiscoveredProfile) -> list[str]:
    return [profile.username, *(profile.extra or {}).get("usernames", [])]


class CrossLinkAgent:
    # ------------------------------------------------------------------ merge
    def merge(self, db: Session, job: DiscoveryJob, found: list[FoundProfile]) -> int:
        """Persist ``found`` into the job. Returns the number of new profiles."""
        index: dict[str, DiscoveredProfile] = {}
        for p in db.scalars(select(DiscoveredProfile).where(DiscoveredProfile.job_id == job.id)):
            for url in [p.normalized_url, *aliases_of(p)]:
                index.setdefault(url, p)
        created = 0
        for item in found:
            addresses = [item.ref.url, *item.aliases]
            profile = next((index[u] for u in addresses if u in index), None)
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
                    extra={"sources": [item.source], "aliases": list(item.aliases)},
                )
                db.add(profile)
                db.flush()
                created += 1
            else:
                extra = dict(profile.extra or {})
                if item.source not in extra.get("sources", []):
                    extra["sources"] = [*extra.get("sources", []), item.source]
                known = {profile.normalized_url, *extra.get("aliases", [])}
                new_aliases = [u for u in addresses if u not in known]
                if new_aliases:
                    extra["aliases"] = [*extra.get("aliases", []), *new_aliases]
                names = {profile.username, *extra.get("usernames", [])}
                if item.ref.username not in names:
                    # The same account under another name (e.g. @handle next to its channel id).
                    extra["usernames"] = [*extra.get("usernames", []), item.ref.username]
                if extra != profile.extra:
                    profile.extra = extra
                if not profile.display_name and item.display_name:
                    profile.display_name = item.display_name
            for url in addresses:
                index.setdefault(url, profile)
            self._attach(db, job, profile, item.evidence_type, item.source_url, item.description, item.details)
        db.flush()
        return created

    # ------------------------------------------------------------------ analyze
    def analyze(self, db: Session, job: DiscoveryJob) -> dict[str, int]:
        """Add link-based evidence across the job's profiles. Returns counts per evidence type."""
        website = site_host(job.website_url)
        counts: dict[str, int] = {}
        if website is None:
            return counts
        for profile in db.scalars(select(DiscoveredProfile).where(DiscoveredProfile.job_id == job.id)):
            evidence = list(db.scalars(select(ProfileEvidence).where(ProfileEvidence.profile_id == profile.id)))
            back = next(
                (
                    link
                    for e in evidence
                    for link in (e.details or {}).get("links", [])
                    if isinstance(link, str) and same_site(link, website)
                ),
                None,
            )
            if back is None:
                continue
            website_links_it = any(e.evidence_type == EVIDENCE_WEBSITE_LINK for e in evidence)
            if website_links_it:
                kind = EVIDENCE_RECIPROCAL
                text = f"Links back to your website ({website}), which links to it: the two point at each other"
            else:
                kind = EVIDENCE_BACKLINK
                text = (
                    f"Links to your website ({website}), but your website does not link back, "
                    "so this is not proof on its own"
                )
            if self._attach(db, job, profile, kind, profile.profile_url, text, {"linked_url": back}):
                counts[kind] = counts.get(kind, 0) + 1
        db.flush()
        return counts

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _attach(
        db: Session,
        job: DiscoveryJob,
        profile: DiscoveredProfile,
        kind: str,
        source_url: str | None,
        description: str,
        details: dict | None,
    ) -> bool:
        have = {
            (e.evidence_type, e.source_url)
            for e in db.scalars(select(ProfileEvidence).where(ProfileEvidence.profile_id == profile.id))
        }
        if (kind, source_url) in have:
            return False
        db.add(
            ProfileEvidence(
                profile_id=profile.id,
                user_id=job.user_id,
                evidence_type=kind,
                source_url=source_url,
                description=description,
                details=details or {},
            )
        )
        db.flush()
        return True
