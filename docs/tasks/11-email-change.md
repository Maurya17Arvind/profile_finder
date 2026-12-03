# Task 11 — E-mail address change

- **Branch:** `feature/email-change`
- **Phase:** 1 — Foundation (completes the phase)

## Scope
Signed-in users can change the address they sign in with. The new address must be proven before
anything changes, the old address is always told, and the change ends every session.

## Flow
1. **Request** (`POST /auth/email-change`, signed in, rate-limited): the user gives the new address and their
   current password.
   - Wrong password → `400 invalid_password`; same address (case-insensitive) → `400 same_email`.
   - If the address is free, a single-use `change_email` link (1 hour) goes to the **new** address, and a notice
     with the new address masked (`a***@example.com`) goes to the **old** one.
   - If the address already belongs to an account, that account gets a notice and no link. The response is the
     same `202` message either way, so the endpoint does not reveal which addresses are registered.
   - Audited as `account.email_change_requested`.
2. **Confirm** (`POST /auth/email-change/confirm`, no auth needed; the tenant comes from the token):
   - The token is bound to the user's current e-mail and `token_version`, so it stops working once used and
     also after a password change, a "sign out everywhere", or another e-mail change.
   - If someone registered the address in the meantime → `409 email_taken` (also on a unique-index race).
   - On success: the e-mail is updated and marked verified, `token_version` is bumped, all sessions are
     revoked, the refresh cookie is cleared, and the old address gets a "your e-mail was changed" notice.
   - Audited as `account.email_changed`. Only the e-mail **domains** are stored in the audit details.

## Frontend
- **Settings → Profile**: the e-mail is now its own card with a **Change** button. It opens an inline form for the new
  address and current password. Server errors attach to the matching field, and success shows the
  "link expires in 1 hour" notice. The address shown does not change until the link is opened.
- New `/auth/confirm-email-change?token=` page. It shows confirming, success or "link not valid" (with a way to
  request a new link), and it clears the local session on success. The confirm call is excluded from
  the interceptor's refresh-and-retry.
- Both audit actions appear in the dashboard activity feed.

## Configuration
`backend/.env(.example)` now uses `127.0.0.1` rather than `localhost` for Postgres, Redis and SMTP. Compose binds
those ports to IPv4 only, and on Windows `localhost` tries `::1` first and stalls.

## Tests
- Backend `tests/test_email_change.py` (7):
  - Full flow: who gets which e-mail, masking, nothing changing before confirmation, every session ended, old address refused at sign-in, audit actions.
  - The link is single-use.
  - A password change cancels a pending link.
  - Password and different-address checks, validation, and the auth requirement.
  - A taken address is not revealed.
  - An address taken after the request is rejected.
  - Forged, wrong-purpose and fingerprint-less tokens are rejected.
- `test_email_change_on_postgres`: the request and the unauthenticated confirm work under the restricted RLS role.
  81 backend tests pass in total, including PostgreSQL. 19 frontend tests pass.
- Browser end-to-end run against the live dev stack and Mailpit, with a throw-away user. All steps pass with no page errors or CSP violations:
  - Field validation.
  - Wrong password and same-address errors shown on the right fields.
  - Request notice shown, with the address unchanged.
  - Link sent to the new address, masked notice to the old one.
  - Confirmation page shown, and the link is single-use.
  - Old session ended, the old address is refused at sign-in, and the new address signs in.
  - Activity feed entry.
