# Task 12 — Platform adapter framework

- **Branch:** `feature/platform-adapters`
- **Phase:** 2 — AI engine

## Scope
This task adds the adapter layer that the discovery orchestrator (Task 13) calls. It also adds a public endpoint that reports each
platform's **real** integration status.

## Design (`backend/app/integrations/`)
| Module | Role |
|---|---|
| `base.py` | `PlatformAdapter` contract (`state`, `match_profile_url`, `lookup`). Also: the result types (`ProfileRef`, `FoundProfile`, `LookupRequest/Result`) and the error types `AdapterUnavailable`, `TransientAdapterError` (retry) and `PermanentAdapterError`. |
| `registry.py` | `@register` decorator, `get_adapter`, `identify_profile_url`. The orchestrator only uses this module, so adding a platform never changes the orchestrator. |
| `platforms.py` | One adapter for each of the nine platforms: the documented access requirement plus profile-URL recognition. |
| `website.py` | The user's own website: the one source that needs no platform approval. |
| `safe_http.py` | SSRF-hardened fetcher for user-supplied URLs. |
| `links.py` | Extracts outbound links from HTML (`<a href>` and `rel="me"` links, honouring `<base href>`). |

### Honest status
No platform API is approved or configured, so every social adapter reports `requires_approval` or `not_configured`.
Each one gives a reason that names the actual requirement, for example Meta App Review, LinkedIn partner approval, or the X paid tier.
A lookup through such an adapter raises `AdapterUnavailable`. It never guesses, scrapes or fabricates a profile. The YouTube
Data API and OAuth sign-in lookups are Phase 3. An adapter switches to `available` only once it has been tested with
approved credentials.

### Profile-URL recognition
Each adapter recognises its own profile URLs and turns them into a canonical form. Its rules:
- **Hosts:** accepts the platform's alternative hosts (`twitter.com`/`x.com`, `threads.net`/`.com`, country subdomains and `m.` mobile hosts).
- **Rejected links:** share, intent, post, video, group and company links.
- **Handles:** validates the handle against the platform's username rules.

This recognition runs locally on links the user published. It never contacts the platform.

### Website adapter
- Reads **one page**: the address the user gave. It never follows the links it finds.
- Honours `robots.txt` (RFC 9309):
  - A missing file (4xx) allows the read.
  - An unreachable file (5xx or network error) is treated as a full disallow.
  - A disallow is reported to the user.
- Keeps only links to platforms the job covers. The number of ignored links is reported; the links themselves are not stored.
- Each kept link becomes `website_link` evidence with the page URL as its source, noting `rel="me"` when present.

### SSRF protection (`SafeFetcher`)
- Only `http` and `https` on ports 80 and 443. No credentials in the URL. No single-label or `.local`/`.internal` hostnames.
- Every DNS answer must be globally routable. Loopback, RFC 1918, link-local and cloud metadata (`169.254.169.254`), CGNAT, multicast, reserved and IPv4-mapped IPv6 addresses are refused.
- The connection goes to the **IP that was checked**, so DNS rebinding cannot redirect it. HTTPS keeps SNI and certificate verification on the real hostname.
  - Verified live: a hostname that does not match the certificate fails with `CERTIFICATE_VERIFY_FAILED`.
  - Keep-alive is disabled, so a pooled connection is never reused for another hostname.
- Redirects are followed by hand, at most 3 hops, and each hop is checked again.
- 10 s timeout and a 1 MB response cap, both configurable with `DISCOVERY_FETCH_TIMEOUT_SECONDS` and `DISCOVERY_FETCH_MAX_BYTES`.
- Environment proxies are ignored. The user agent is `ProfileFinderBot/1.0 (+<site>/about/bot)`.

## API
`GET /api/v1/integrations` is public. For each platform it returns `status`, `reason` and `lookup_available`, plus:
- `link_detection`: whether links to the platform on the user's site are recognised;
- `supports_oauth` and `supports_public_lookup`;
- `docs_url`.

`integration_service.sync_integrations()` copies the same data into `platform_integrations` for the admin dashboard.

## Tests
`tests/test_integrations.py` has 55 tests:
- URL recognition: 13 profile forms, plus 15 non-profile URLs including look-alike hosts.
- Every platform has an adapter, and none claims access it lacks.
- The endpoint, and idempotent sync.
- 16 unsafe-URL cases, including DNS rebinding and mixed answers.
- The request goes to the checked IP with the original Host and SNI.
- A redirect to the metadata IP is refused. A redirect loop, the size cap and timeouts are handled.
- Website adapter: scope filtering and de-duplication, `rel="me"`, the three robots.txt outcomes, HTTP error handling.

The full suite passes, including PostgreSQL.
