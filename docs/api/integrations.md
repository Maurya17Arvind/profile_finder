# API — Integrations (`/api/v1/integrations`)

| Method | Path | Auth | Success |
|---|---|---|---|
| GET | `/integrations` | – | `200 IntegrationOut[]` |

```json
{ "platform": "instagram", "display_name": "Instagram", "status": "requires_approval",
  "reason": "Instagram has no public profile search API. ...", "lookup_available": false,
  "supports_oauth": true, "supports_public_lookup": false, "link_detection": true,
  "docs_url": "https://developers.facebook.com/docs/instagram-platform" }
```

- `status`: `available | requires_approval | not_configured | degraded | disabled`, the adapter's real state.
- `lookup_available`: true only when the platform's official API can be used right now.
- `link_detection`: links to this platform on the user's own website are recognised (no platform access needed).
- The `website` entry describes the user-website source and is always available.
- `connect_available`: the platform's official sign-in is configured (approved client credentials are set). Only then is a **Connect** button shown. See [oauth.md](oauth.md).
- `connect_reads`: exactly what connecting reads, shown to the user before they connect. `connect_note`: any limitation, e.g. LinkedIn does not share a profile address.

## YouTube Data API v3
Channel lookup by handle with an API key (`YOUTUBE_API_KEY`), public channel data only.

| Key | Health check | `status` |
|---|---|---|
| not set | – | `not_configured` |
| set | not run yet | `degraded` ("not verified yet"); no lookups |
| set | passed | `available` |
| set | quota used up / API unreachable | `degraded` (temporary) |
| set | key rejected, API not enabled, key restricted | `not_configured`, with the reason |

- The health check is one real request (`channels?part=id`, 1 quota unit). It runs hourly in `maintenance.sync_integrations` and, before a job, when the last result is older than 1 h (5 min after a failure). Results are kept in Redis. `GET /integrations` never calls Google.
- Lookup: each username the user supplied is resolved with `channels?part=snippet&forHandle=@name` (1 unit each). Duplicates and invalid handles are skipped without spending quota. Handles with no channel are listed in the step's notes.
- A found channel gets `official_api_match` evidence, plus `user_supplied_username`, and stays **UNCONFIRMED**: a matching handle does not prove ownership. The channel id and the links in its description are stored in the evidence `details` for cross-link analysis.
- A quota or key error during a lookup fails the step with the reason and updates the status at once. A 5xx or 429 is retried.
- The key is sent in the `X-Goog-Api-Key` header, never in a URL.
