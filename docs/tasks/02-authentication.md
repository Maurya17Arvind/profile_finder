# Task 02 — Authentication

- **Branch:** `feature/authentication`
- **Phase:** 1 — Foundation

## Goal
Real, secure e-mail/password authentication with e-mail verification, password reset,
session management and optional TOTP multi-factor authentication.

## Delivered
| Area | Files |
|---|---|
| Endpoints | `backend/app/api/v1/auth.py` |
| Business logic | `backend/app/services/auth_service.py` |
| Request/response schemas, password policy | `backend/app/schemas/auth.py` |
| Auth dependencies (current user, verified user, RBAC, CSRF check) | `backend/app/api/deps.py` |
| Transactional e-mail (SMTP / console / memory) | `backend/app/services/email.py` |
| Audit logging helper | `backend/app/services/audit.py` |
| Redis rate limiter with in-process fallback | `backend/app/core/rate_limit.py` |

## Security design
- **Passwords:** Argon2id; 10–128 chars with a letter and a digit; transparently re-hashed when parameters change.
- **Enumeration resistance:** register, forgot-password and resend-verification respond identically whether or not the e-mail exists; login returns the same error for unknown user and wrong password, with timing equalised by a dummy hash check.
- **Lockout:** after `MAX_FAILED_LOGINS` failures the account is locked for `LOCKOUT_MINUTES`; the counter is committed even though the request fails.
- **Tokens:**
  - Access token: HS256 JWT, 15 min, carries `token_version`. Bumping the version (password change/reset, logout-all) invalidates every outstanding access token.
  - Refresh token: opaque random value in an `HttpOnly; SameSite=Strict; Path=/api/v1/auth` cookie; only its SHA-256 hash is stored (`user_sessions`).
  - Rotation on every refresh; presenting an already-rotated token revokes **all** of the user's sessions (theft detection).
- **CSRF:** cookie-authenticated endpoints (`/refresh`, `/logout`) also require `X-Requested-With: XMLHttpRequest`.
- **Purpose-bound tokens:** verify-email / reset-password / MFA-challenge JWTs carry a `purpose` claim and cannot be swapped. Reset tokens embed a fingerprint of the current password hash, so they are single-use.
- **MFA:** RFC 6238 TOTP; secret Fernet-encrypted at rest; disabling requires password + code.
- **Registration side-effects:** Terms and Privacy consents are written to the append-only consent ledger with policy version, IP and user-agent; a FREE subscription is created.
- **Rate limiting:** per-IP (and per-e-mail where relevant) limits on all unauthenticated auth endpoints; `429` with `Retry-After`.
- **Audit:** register, verify, login, failed login, lockout, logout(-all), password reset/change, MFA events.

## Endpoints
See [docs/api/authentication.md](../api/authentication.md).

## Tests (36 passing: 29 SQLite + 7 PostgreSQL)
`tests/test_auth.py` covers registration (normalisation, validation, duplicate handling),
verification, login gating, indistinguishable failures, lockout, `/me` authorisation,
refresh rotation and reuse detection, CSRF header, logout, logout-all, password
reset (single use, session revocation), change password, MFA enable/login/disable,
encrypted MFA secret, session listing and rate limiting.
`tests/test_postgres_api.py` runs the full flow on PostgreSQL as the RLS-restricted role.

## Verification performed
- `pytest` on SQLite and PostgreSQL 17; `ruff check`.
- Live run: `uvicorn` against PostgreSQL → `/api/health` OK, `/api/docs` served,
  register → verification e-mail logged → unverified login correctly refused.
