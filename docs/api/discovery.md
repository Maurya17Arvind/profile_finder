# API — Discovery (`/api/v1/discovery`, `/api/v1/profiles`)

All endpoints need a Bearer token. Creating a job also needs a verified e-mail address.

| Method | Path | Body | Success |
|---|---|---|---|
| POST | `/discovery` | `consent_id, platforms[], usernames[]?, website_url?, idempotency_key?` | `202 JobDetail` (`200` when the idempotency key matches an existing job) |
| GET | `/discovery` | – | `200 JobSummary[]` (most recent 50) |
| GET | `/discovery/{id}` | – | `200 JobDetail` |
| POST | `/discovery/{id}/cancel` | – | `200 JobDetail` |
| DELETE | `/discovery/{id}` | – | `200 {message}` |
| GET | `/profiles/{job_id}` | – | `200 ProfileOut[]` |

`Idempotency-Key` can be sent as a header instead of the body field.

```json
// JobDetail
{ "id": "uuid", "status": "running", "subject_name": "Jane Doe",
  "platforms": ["instagram", "x"], "website_url": "https://jane.example", "usernames": ["@janedoe"],
  "profiles_found": 2, "consent_id": "uuid", "error": null,
  "created_at": "...", "started_at": "...", "completed_at": null, "cancelled_at": null,
  "steps": [
    { "key": "website", "label": "Your website", "status": "completed", "found": 2, "message": null,
      "notes": ["1 link(s) to platforms you did not select or consent to were ignored and not stored."] },
    { "key": "instagram", "label": "Instagram", "status": "unavailable", "found": 0,
      "message": "Instagram has no public profile search API. ...", "notes": [] }
  ],
  "events": [ { "id": "uuid", "event_type": "job.started", "level": "info", "message": "Discovery started.", "created_at": "..." } ] }

// ProfileOut
{ "id": "uuid", "platform": "x", "username": "JaneDoe", "profile_url": "https://x.com/janedoe", "display_name": null,
  "ownership_status": "STRONG_CROSS_LINK", "confirmation_status": "pending", "created_at": "...",
  "evidence": [ { "evidence_type": "website_link", "source_url": "https://jane.example",
                  "description": "Linked from your website jane.example with rel=\"me\"", "created_at": "..." } ] }
```

- Job `status`: `queued | running | completed | partially_completed | failed | cancelled`.
- Step `status`: `pending | completed | unavailable | failed | retrying`.
- `ownership_status`: `VERIFIED | STRONG_CROSS_LINK | USER_CONFIRMED | UNCONFIRMED | UNAVAILABLE`.

Error codes:
- 404: `consent_not_found`, `job_not_found`
- 403: `consent_revoked`, `consent_expired`, `consent_scope_exceeded`, `plan_limit_platforms`, `plan_limit_jobs`
- 409: `too_many_active_jobs`, `job_not_active`
- 422: `validation_error`, with `details[].field` (for example `website_url`)
- 429: `rate_limited`
