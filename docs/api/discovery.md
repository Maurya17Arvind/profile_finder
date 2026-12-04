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
| POST | `/profiles/{id}/confirm` | – | `200 ProfileOut` |
| POST | `/profiles/{id}/reject` | – | `200 ProfileOut` |
| POST | `/profiles/{id}/undo` | – | `200 ProfileOut` |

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
  "ownership_status": "STRONG_CROSS_LINK", "confirmation_status": "pending", "confirmed_at": null, "created_at": "...",
  "evidence": [ { "evidence_type": "website_link", "source_url": "https://jane.example",
                  "description": "Linked from your website jane.example with rel=\"me\"", "created_at": "..." } ] }
```

- Job `status`: `queued | running | completed | partially_completed | failed | cancelled`.
- Step `status`: `pending | completed | unavailable | failed | retrying`.
- `ownership_status`: `VERIFIED | STRONG_CROSS_LINK | USER_CONFIRMED | UNCONFIRMED | UNAVAILABLE`.

### Evidence types
| `evidence_type` | From | Decides ownership? |
|---|---|---|
| `oauth_connection` | a connected account (official sign-in) | yes: `VERIFIED` |
| `website_link` | the user's website links to the profile | yes: `STRONG_CROSS_LINK` |
| `verified_account_link` | a connected account links to the profile | yes: `STRONG_CROSS_LINK` |
| `reciprocal_link` | the website links to the profile **and** the profile links back | yes: `STRONG_CROSS_LINK` |
| `backlink_to_website` | the profile links to the website, but not the other way | no (anyone can link to a website) |
| `official_api_match` | an official API returned an account with a supplied username | no |
| `user_supplied_username` | the profile's username matches one the user typed | no |

**Cross-link analysis** runs after all steps, before verification. It uses only links the sources already returned (the website's links, and the links published on connected accounts or API results) and makes no requests. Its result is logged as the `crosslink.completed` job event. A link counts as pointing at the website when its host is the website's host or a subdomain of it (`www.` ignored).

**One profile per account.** Sources can report the same account under different addresses, for example a YouTube channel's `/channel/UC…` URL and its `@handle`. Sources give these as aliases; the profile keeps the first address it was found under and records the others, and its other usernames, in `extra.aliases` and `extra.usernames`. Connected-account and username matches check all of them.

### Reviewing results

The user reviews each result once the discovery has finished:

- **confirm**: the account is theirs. `confirmation_status` becomes `confirmed` and `ownership_status` becomes `USER_CONFIRMED`.
- **reject**: it is not theirs. `confirmation_status` becomes `rejected`. The profile and its evidence are kept so the decision can be undone, and `ownership_status` stays what the evidence earned.
- **undo**: back to `pending`, with the category the evidence earned (a confirmation never erases it).

`confirmed_at` is when the user confirmed or rejected it (`null` while pending). Repeating the current decision changes nothing and logs nothing. Each change is audited as `profile.confirmed`, `profile.rejected` or `profile.decision_undone` and appears in the dashboard's recent activity. While the discovery is queued or running the endpoints return `409 job_still_running`, so the verification step can never overwrite a decision. Limited to 120 decisions per minute per user.

Error codes:
- 404: `consent_not_found`, `job_not_found`, `profile_not_found`
- 403: `consent_revoked`, `consent_expired`, `consent_scope_exceeded`, `plan_limit_platforms`, `plan_limit_jobs`
- 409: `too_many_active_jobs`, `job_not_active`, `job_still_running`
- 422: `validation_error`, with `details[].field` (for example `website_url`)
- 429: `rate_limited`
