"""The user's own connected accounts as a discovery source.

Not a platform adapter: it reads nothing over the network. Each account the user connected
through official sign-in becomes a profile with ``oauth_connection`` evidence (VERIFIED), and
each link the owner published on that account that points to another in-scope profile
becomes ``verified_account_link`` evidence (STRONG_CROSS_LINK).
"""

from __future__ import annotations

from app.core.config import Settings
from app.integrations.base import (
    AdapterUnavailable,
    FoundProfile,
    IntegrationState,
    LookupRequest,
    LookupResult,
    ProfileRef,
)
from app.integrations.registry import get_adapter, identify_profile_url
from app.models.enums import IntegrationStatus

EVIDENCE_OAUTH = "oauth_connection"
EVIDENCE_VERIFIED_LINK = "verified_account_link"


class ConnectedAccountsSource:
    display_name = "Your connected accounts"

    def state(self, settings: Settings) -> IntegrationState:  # noqa: ARG002
        return IntegrationState(IntegrationStatus.AVAILABLE, "Accounts you connected through official sign-in.")

    def lookup(self, request: LookupRequest, fetcher, settings: Settings) -> LookupResult:  # noqa: ARG002
        if not request.connected:
            raise AdapterUnavailable("You have no connected account on the selected platforms.")
        result = LookupResult()
        ignored = 0
        for account in request.connected:
            adapter = get_adapter(account.platform)
            label = adapter.display_name
            if not account.profile_url:
                result.notes.append(
                    f"Your {label} connection proves the account is yours, but {label} does not share its "
                    "profile address, so it cannot be listed or matched."
                )
                continue
            own = ProfileRef(account.platform, account.username or account.profile_url, account.profile_url)
            result.profiles.append(
                FoundProfile(
                    ref=own,
                    source="connected_account",
                    evidence_type=EVIDENCE_OAUTH,
                    source_url=None,
                    description=f"You signed in to this account through {label}",
                    display_name=account.display_name,
                    # Kept for cross-link analysis (e.g. a link back to your website).
                    details={"links": list(account.links)},
                    aliases=tuple(u for u in [adapter.account_url(account.external_id)] if u and u != own.url),
                )
            )
            for link in account.links:
                ref = identify_profile_url(link)
                if ref is None or ref.url == own.url:
                    continue
                if ref.platform not in request.platforms:
                    ignored += 1
                    continue
                result.profiles.append(
                    FoundProfile(
                        ref=ref,
                        source="connected_account",
                        evidence_type=EVIDENCE_VERIFIED_LINK,
                        source_url=own.url,
                        description=f"Linked from your verified {label} account",
                        details={"linked_url": link},
                    )
                )
        if ignored:
            result.notes.append(
                f"{ignored} link(s) to platforms you did not select or consent to were ignored and not stored."
            )
        return result
