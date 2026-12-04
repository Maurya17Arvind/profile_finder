# Task 18 — User confirmation of results

- **Branch:** `feature/profile-confirmation`
- **Phase:** 4 — Verification

## Scope
The user can confirm that a result is their account, mark it as not theirs, or undo either decision. The evidence engine, verification categories and duplicate merging already exist (Tasks 13 and 17); this adds the user's own decision.

Details: [docs/api/discovery.md](../api/discovery.md#reviewing-results).

## Backend
- `POST /profiles/{id}/confirm`, `/reject` and `/undo` return the updated profile.
  - Confirm: `confirmed` and `USER_CONFIRMED`.
  - Reject: `rejected`; the profile and evidence are kept and the evidence category stays.
  - Undo: `pending` with the evidence category. The category is saved in `extra.evidence_status` before a confirmation replaces it, so undoing never loses it.
- Only after the discovery has finished (`409 job_still_running`), so the verification step cannot overwrite a decision.
- Another user's profile returns `404 profile_not_found`. Rate limited to 120 per minute.
- Audited as `profile.confirmed`, `profile.rejected`, `profile.decision_undone` and shown in recent activity. Repeating a decision is a no-op.
- `ProfileOut.confirmed_at` added.

## Frontend
- Job page: each finished result asks "Is this your account?" with **Yes, it's mine** and **Not mine**.
- Confirmed results show the date and an Undo button.
- Rejected results move to a "Not yours" list below, with Undo. The results count excludes them.
- While the job runs, the card says results can be reviewed once it finishes.
- Errors appear on the card concerned; each decision is announced to screen readers.
- `DiscoveryService.decide()`, with a spec. Activity labels for the three audit actions.

## Tests
- Backend: 204 tests pass, including the Postgres suite. `tests/test_profile_confirmation.py` covers:
  - confirm, then reject (category restored), then undo;
  - reject keeping the evidence;
  - repeating a decision logging once;
  - recent activity;
  - another user's or an unknown profile (404), no token (401);
  - a running job (409).
- Frontend: 29 unit tests pass; the production build is clean.
- Live on the Docker stack (real worker, real python.org) at 1280 and 390 px: confirm, reject (moves to "Not yours"), reload (kept), undo, and recent activity. No page errors, CSP violations or horizontal overflow.
