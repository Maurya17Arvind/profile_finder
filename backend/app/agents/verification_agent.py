"""Verification Agent: assigns each profile an ownership category from its evidence.

Rules (no scores, no names, never anything visual):

* ``USER_CONFIRMED`` the user has explicitly approved it (kept as-is).
* ``VERIFIED`` it matches an account the user connected through OAuth.
* ``STRONG_CROSS_LINK`` the user's own website (or a verified account) links to it, or it and
  the website link to each other (``reciprocal_link``).
* ``UNCONFIRMED`` anything else.

A username the user typed is recorded as supporting evidence but is not enough on its own.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.crosslink_agent import aliases_of, usernames_of
from app.models import ConnectedAccount, DiscoveredProfile, DiscoveryJob, ProfileEvidence
from app.models.enums import ConfirmationStatus, ConnectedAccountStatus, OwnershipStatus

STRONG_EVIDENCE = {"website_link", "verified_account_link", "reciprocal_link"}
EVIDENCE_OAUTH = "oauth_connection"
EVIDENCE_USERNAME = "user_supplied_username"


def _handle(value: str | None) -> str:
    return (value or "").strip().lstrip("@").lower()


class VerificationAgent:
    def classify(self, db: Session, job: DiscoveryJob) -> dict[str, int]:
        connected = list(
            db.scalars(
                select(ConnectedAccount).where(
                    ConnectedAccount.user_id == job.user_id, ConnectedAccount.status == ConnectedAccountStatus.ACTIVE
                )
            )
        )
        supplied = {_handle(u) for u in job.usernames or []}
        counts: dict[str, int] = {}
        profiles = db.scalars(select(DiscoveredProfile).where(DiscoveredProfile.job_id == job.id))
        for profile in profiles:
            evidence = list(db.scalars(select(ProfileEvidence).where(ProfileEvidence.profile_id == profile.id)))
            types = {e.evidence_type for e in evidence}
            addresses = {u.rstrip("/").lower() for u in [profile.normalized_url, *aliases_of(profile)]}
            names = {_handle(n) for n in usernames_of(profile)}

            account = next(
                (
                    a
                    for a in connected
                    if a.platform == profile.platform
                    and (
                        (a.profile_url and a.profile_url.rstrip("/").lower() in addresses)
                        or (a.username and _handle(a.username) in names)
                    )
                ),
                None,
            )
            if account is not None and EVIDENCE_OAUTH not in types:
                self._add(db, profile, EVIDENCE_OAUTH, None, "Matches an account you connected and signed in to")
            if names & supplied and EVIDENCE_USERNAME not in types:
                self._add(db, profile, EVIDENCE_USERNAME, None, "Matches a username you provided")

            if profile.confirmation_status == ConfirmationStatus.CONFIRMED:
                status = OwnershipStatus.USER_CONFIRMED
            elif account is not None:
                status = OwnershipStatus.VERIFIED
            elif types & STRONG_EVIDENCE:
                status = OwnershipStatus.STRONG_CROSS_LINK
            else:
                status = OwnershipStatus.UNCONFIRMED
            profile.ownership_status = status
            counts[status.value] = counts.get(status.value, 0) + 1
        db.flush()
        return counts

    @staticmethod
    def _add(db: Session, profile: DiscoveredProfile, kind: str, source_url: str | None, description: str) -> None:
        db.add(
            ProfileEvidence(
                profile_id=profile.id,
                user_id=profile.user_id,
                evidence_type=kind,
                source_url=source_url,
                description=description,
            )
        )
