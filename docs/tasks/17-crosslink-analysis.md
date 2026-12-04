# Task 17 — Cross-link and reciprocal-link analysis

- **Branch:** `feature/crosslink-analysis`
- **Phase:** 3 — Official integrations

## Scope
After every source has run, discovery now compares the links between the user's website and the profiles found. It also merges an account found under two addresses into one profile.

Details: [docs/api/discovery.md](../api/discovery.md#evidence-types).

## Backend
- `CrossLinkAgent.merge` is now alias-aware.
  - A `FoundProfile` can carry `aliases`, other canonical URLs of the same account. The profile keeps its first address and records the others, plus any other usernames, in `extra.aliases` and `extra.usernames`.
  - New adapter hook `account_url(external_id)`. YouTube returns `/channel/UC…`.
  - The YouTube API result and a connected YouTube account give their channel URL as an alias, so a website link by channel id and a handle lookup or connection merge into one profile.
  - A missing display name is filled in from later sources.
- `CrossLinkAgent.analyze` runs after all steps, before verification, and makes no network calls.
  - It compares the website's host (and subdomains, `www.` ignored) with the links each profile published. These are kept in evidence `details.links` by the YouTube API and connected-account sources.
  - The website and the profile link to each other: `reciprocal_link`, which is strong (`STRONG_CROSS_LINK`).
  - Only the profile links to the website: `backlink_to_website`, which is supporting only and says so.
  - Idempotent. The result is logged as the `crosslink.completed` job event.
- Verification:
  - `reciprocal_link` is added to the strong evidence;
  - connected-account matching checks every address and username of a profile;
  - supplied usernames match any of a profile's usernames.
- `ConnectedIdentity.external_id` is passed to discovery.

## Frontend
- Job page: strong evidence keeps the green check; supporting evidence gets a neutral dashed icon and muted text, with "Proof" and "Supporting" labels for screen readers.
- `isStrongEvidence()` in `shared/utils/jobs.ts`, with a spec.
- The Strong cross-link explanation now mentions mutual links.

## Tests
- Backend: 197 tests pass, including the Postgres suite. `tests/test_crosslinks.py` covers:
  - same-site matching, including look-alike domains;
  - channel id and handle merging, with a reciprocal link making the profile `STRONG_CROSS_LINK` and logging the event;
  - a one-way back-link staying `UNCONFIRMED`;
  - no website, and links to other sites;
  - a connected channel merging with a website link by channel id (`VERIFIED`);
  - idempotent re-analysis, and `account_url`.
- Frontend: 26 unit tests pass; the production build is clean.
- Live on the Docker stack (real worker, real python.org): a throw-away user with a seeded connected X account for @ThePSF that links to python.org. python.org links to twitter.com/ThePSF. The result:
  - one merged profile, `VERIFIED`;
  - evidence `oauth_connection`, `website_link` and `reciprocal_link`;
  - the `crosslink.completed` event;
  - zero page or CSP errors.

## Not done
- Links *between* platform profiles (e.g. a channel linking to an Instagram account) are only used when they come from a connected account. Treating a link from an unverified profile as evidence would let anyone vouch for anyone.
