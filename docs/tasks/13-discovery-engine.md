# Task 13 — Agent orchestrator, Celery workers and discovery API

- **Branch:** `feature/discovery-engine`
- **Phase:** 2 — AI engine

## Scope
This task adds the discovery workflow from the spec (steps 6–12 and 15): validate consent and create a job,
queue it in Redis, run it on a Celery worker, collect permitted links, analyse cross-links, evaluate evidence,
save the results, and let the user cancel or delete. The Report Agent (PDF and notification, steps 13–14) is Phase 5.

## Agents (`backend/app/agents/`)
| Agent | Responsibility |
|---|---|
| `orchestrator.py` | Runs a job through the agents and owns the guarantees below. |
| `consent_agent.py` | Re-validates the consent (active, not revoked or expired, covers every platform) before the first step and between steps. |
| `discovery_agent.py` | Turns the identifiers into an ordered plan: the user's website first, then each selected platform. |
| `platform_agent.py` | Runs one adapter. Applies an outbound rate limit per platform (30/min, shared through Redis), short in-process retries with exponential backoff, and maps every outcome to a step status. It never leaks exception details. |
| `crosslink_agent.py` | Merges results into one profile per canonical URL and attaches each piece of evidence once. |
| `verification_agent.py` | Assigns the ownership category from the evidence. |

### Ownership rules
No scores and no name similarity. Nothing visual is ever used.

| Category | When |
|---|---|
| `USER_CONFIRMED` | The user approved the profile (Phase 4 UI). This category is kept on re-runs. |
| `VERIFIED` | The profile matches an account the user connected through OAuth (Phase 3 connects accounts). `oauth_connection` evidence is added. |
| `STRONG_CROSS_LINK` | The user's own website (or a verified account) links to the profile. |
| `UNCONFIRMED` | Anything else. A matching username the user typed is recorded as supporting evidence but is not enough on its own. |

## Guarantees
- **Runs once.** A worker claims the job atomically (`queued` → `running` with its task id). A duplicate or re-dispatched
  task does nothing. A Celery retry, or a redelivery after a worker crash (`acks_late` with
  `reject_on_worker_lost`), keeps the same task id and claims the job again.
- **Idempotent and resumable.** Each step's outcome is saved in `progress` as soon as the step ends. A retry skips steps that are
  already done, and profiles are keyed by `(job_id, normalized_url)`.
- **Retries with backoff.**
  - A transient failure (timeout, 5xx, rate limit) is retried once in-process.
  - If it still fails, the step is marked `retrying` and Celery retries the task with exponential backoff (30 s · 2ⁿ, capped at 300 s, 3 retries).
  - On the final attempt the step becomes `failed`.
- **Timeouts.** Soft limit 600 s, hard limit 660 s. On the soft limit, unfinished steps are marked failed and the job is closed cleanly.
- **Cancellation.** `POST /discovery/{id}/cancel`, deleting the job, or revoking its consent marks the job `cancelled` and
  revokes the Celery task. A running worker sees the new status at its next checkpoint and stops. An expired consent also
  stops the job.
- **Failure tracking.** Every step and state change is written to `job_events` with a level. An adapter crash is contained:
  that step fails with a generic message and the rest of the job continues.
- **Least privilege.** The worker uses the system context only to claim the job. It then switches off RLS bypass and runs as the
  job owner's tenant. A PostgreSQL test checks this under the restricted role.
- **Monitoring and recovery.** `maintenance.sweep_jobs` runs every minute from beat:
  - It re-dispatches jobs still queued after 120 s, for example when the broker was down at creation.
  - It fails `running` jobs that have been silent longer than the hard limit plus 10 minutes.
  - `maintenance.sync_integrations` runs hourly and at worker start.
- **Final status.**
  - `completed`: no step failed. Unavailable platforms are not failures.
  - `partially_completed`: some steps failed and at least one completed.
  - `failed`: steps failed and none completed.

## API
| Method | Path | Notes |
|---|---|---|
| POST | `/discovery` | `202 JobDetail`. Body: `consent_id`, `platforms`, `usernames` (≤ 10), `website_url`, optional `idempotency_key` (or the `Idempotency-Key` header). A repeat with the same key returns `200` and the same job. |
| GET | `/discovery` | The 50 most recent jobs with profile counts. |
| GET | `/discovery/{id}` | Steps (one per adapter: status, found, message, notes) and the event timeline. |
| POST | `/discovery/{id}/cancel` | `409 job_not_active` if the job has already finished. |
| DELETE | `/discovery/{id}` | Stops the job if needed, then deletes it with its profiles, evidence, events, reports and upload. Audited. |
| GET | `/profiles/{job_id}` | Profiles with their ownership category and evidence (source URLs). |

Checks when a job is created:
- Verified user, and an active consent that covers the selected platforms.
- Plan limits: platforms per job and jobs per period (`403 plan_limit_*`).
- At most `DISCOVERY_MAX_ACTIVE_JOBS` (2) jobs active at once (`409 too_many_active_jobs`).
- Rate limit: 10 creations per minute.
- The website URL gets an immediate SSRF check, with no DNS lookup (`422` on `website_url`). The worker checks it again with DNS before fetching.

Activity feed entries: `discovery.job_created`, `discovery.job_cancelled` and `discovery.job_deleted`.

## Deployment
Docker Compose gains `worker` (queues `default` and `discovery`, health checked with `celery inspect ping`) and `beat`.
Without Docker, run `celery -A app.workers.celery_app worker -Q default,discovery --pool=solo` on Windows, and a
single `beat`.

## Tests
- `tests/test_discovery.py` (19 tests). They run the real orchestrator in eager mode, with a fake website served through the real `SafeFetcher`:
  - Full flow: website links, scope filtering, evidence and audit.
  - Nothing is invented without a website.
  - A website failure fails the job.
  - `VERIFIED` through a connected account.
  - Validation, plan, active-job and monthly limits.
  - Idempotency key.
  - Cancel and delete; a late task is a no-op.
  - Tenant isolation.
  - Revoking consent cancels queued jobs.
  - Runs once and resumes without repeating steps.
  - Transient failure: retry, give up, and recovery.
  - Expired consent stops the job at a checkpoint.
  - An adapter crash is contained without leaking details.
  - The sweeper re-queues and fails stale jobs.
- `test_discovery_worker_on_postgres`: the whole pipeline runs as the restricted RLS role, and a second tenant cannot see the results.
- 156 backend tests pass in total.
- Live run through the Compose stack (nginx → API → Redis → Celery worker → PostgreSQL) on a real public page:
  - The job completed.
  - The site's link to its X profile was stored as `STRONG_CROSS_LINK` with its source URL.
  - Each platform without approved access reported why.
