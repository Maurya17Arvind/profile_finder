# Task 07 — Dashboard

- **Branch:** `feature/dashboard`
- **Phase:** 1 — Foundation

## Goal
Replace the placeholder dashboard with a data-driven overview, using real data only. Nothing
is invented: a new account shows zeros and honest empty states.

## Backend
`GET /api/v1/account/overview` (authenticated) returns everything the page needs in one
round trip. See [docs/api/account.md](../api/account.md).

| Section | Source |
|---|---|
| `plan` | Latest subscription (falls back to Free), limits from `config/plans.json`, jobs created in the current billing period (subscription period, else calendar month), active connected accounts |
| `stats` | Discovery jobs, discovered profiles by confirmation status, active discovery consents, ready reports |
| `security` | E-mail verified, MFA, active (unrevoked, unexpired) sessions, last sign-in |
| `recent_jobs` | 5 newest jobs with profile counts |
| `recent_activity` | 8 newest audit events, from an allow-list of user-facing actions |

Isolation: every query filters on `user_id` **and** runs under the request's RLS tenant
context, so one layer failing cannot leak another user's data. `audit_logs` is read through
its `subject_user_id` policy.

Files: `app/schemas/account.py`, `app/services/dashboard_service.py`, `app/api/v1/account.py`.

## Frontend
- `features/dashboard/`: greeting, KPI row (4 stat tiles), getting-started checklist
  (hidden once complete; steps from later phases are marked *Soon*, not faked), recent
  discoveries (empty state), recent account activity, plan usage, account security.
- `shared/components/meter.ts`: ratio-against-limit meter. Brand fill on a lighter
  brand track, amber at ≥ 80 %, red with a "Limit reached" label at 100 %. It uses
  `role="meter"` with value text, so state is never conveyed by colour alone.
- `shared/utils/format.ts` (`timeAgo`, `compactNumber`, `describeUserAgent`) and
  `shared/utils/activity.ts` (audit action → label/icon/tone).
- `core/services/account.service.ts`. There are loading skeletons and an error alert with retry.
- `parseApiError` no longer shows Angular's raw "Http failure response for …" text.

## Tests
- Backend `tests/test_dashboard.py` (5): auth required, empty new-user state, counts across
  jobs/profiles/consents/reports, paid-plan limits, no cross-user data. PostgreSQL:
  `test_dashboard_overview_on_postgres` proves RLS isolation as the restricted role.
- Frontend: `format.spec.ts`, `meter.spec.ts` (6 new tests, 17 total).
- Verified in the browser at http://localhost:4300 as a real signed-in user.
