# Task 16 — YouTube Data API lookup

- **Branch:** `feature/youtube-api`
- **Phase:** 3 — Official integrations

## Scope
This task adds YouTube channel lookup through the official YouTube Data API v3 with an API key. YouTube is the first platform whose status can become `available`. That happens only after the configured key has passed a live health check. **It has not been tested with an approved key yet**, so the integration is not claimed to work end to end.

Details: [docs/api/integrations.md](../api/integrations.md#youtube-data-api-v3).

## Backend
- `app/integrations/youtube.py`: `YouTubeAdapter` (moved out of `platforms.py`; URL recognition unchanged).
  - `state()`: `not_configured` without a key, `degraded` until verified, `available` after a passing check, and the real reason after a failure.
  - `check_health()`: one `channels?part=id` request (1 quota unit).
  - `prepare()`: re-checks before a job when the last result is stale (1 h after a pass, 5 min after a failure).
  - `lookup()`: `channels?part=snippet&forHandle=@name` per supplied username.
    - Duplicates and invalid handles are skipped without spending quota.
    - Handles with no channel go in the step's notes.
    - A found channel gets `official_api_match` evidence and stays `UNCONFIRMED`, because a handle match is not proof of ownership.
    - The channel id and the links in its description are kept in the evidence details.
  - Google errors are mapped:
    - quota used up: temporary, `degraded`;
    - key invalid, API not enabled, or key restricted: `not_configured` with the reason;
    - 5xx or 429: transient and retried.
  - The key is sent in the `X-Goog-Api-Key` header only, never in a URL or log.
- `app/integrations/health.py`: health results in Redis (per environment, 2 h TTL) with an in-process fallback.
- `PlatformAdapter` gains the optional hooks `check_health()` and `prepare()`. The platform agent calls `prepare()` before each step. `sync_integrations` (hourly in beat) runs every adapter's health check first.
- `urls_in` moved to `app/integrations/links.py` and is shared by the OAuth provider and the API adapter.
- Setting `YOUTUBE_API_KEY` (plus `YOUTUBE_API_TIMEOUT_SECONDS`) is in both `.env.example` files and in `docker-compose.yml`.

## Tests
- Backend: 183 tests pass, including the Postgres suite. `tests/test_youtube.py` (16 tests, mocked Google API) covers:
  - no key, and an unverified key: no lookups, and the status endpoint never calls Google;
  - a passing check making YouTube available, with the key in the header only;
  - every failure mapping, including a rejected key and an unreachable API;
  - stale re-checks, and the sync running health checks;
  - handle lookup with de-duplication, invalid and missing handles;
  - quota and 5xx errors during a lookup;
  - a full discovery job where the channel is found but stays `UNCONFIRMED`.
- Live: an invalid key sent to the real Google API returned `API_KEY_INVALID` / `badRequest`. The adapter turned it into "key rejected" (`not_configured`), confirming the real error format and that the header carries the key.
- Docker: the rebuilt stack shows YouTube as `not_configured` with the new reason, and `maintenance.sync_integrations` runs cleanly.

## Not done
- A lookup with a real, approved key. Set `YOUTUBE_API_KEY` (restricted to the YouTube Data API v3) to enable and verify it.
- When the user's website links to `/channel/UC…` and the API finds the same channel by handle, the result currently lists two profiles. Merging them by channel id belongs to cross-link analysis (next task).
