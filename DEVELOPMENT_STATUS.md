# Development Status — ProfileFinder AI

_Last updated: 2026-12-04_

Only features that are implemented **and** covered by passing tests are listed as completed.

## Completed
- [x] Task 00 — Project structure & architecture docs
- [x] Task 01 — FastAPI foundation, 14-table schema, Alembic migrations, PostgreSQL RLS + append-only ledgers (tested on PostgreSQL 17)
- [x] Task 02 — Authentication: register, e-mail verification, login with lockout, TOTP MFA, rotating refresh tokens with reuse detection, password reset/change, rate limiting, audit log (36 tests)
- [x] Task 03 — Consent ledger (grant/list/revoke), job cancellation on revoke, deletion workflows (discovery data / all personal data / account), storage abstraction; ledger-trigger bug found on PostgreSQL and fixed in migration 0003 (57 tests)
- [x] Task 04 — Angular 22 app: Material + Tailwind theme, layouts, auth interceptor with refresh, guards, landing page (pricing from API), legal pages, login/MFA/register/verify/forgot/reset screens (11 frontend tests, verified live through the dev proxy)
- [x] Task 05 — Brand palette (#5C7E8F / #A2A2A2 / #D4DDE2 / #FFFFFF): generated Material M3 theme, Tailwind brand tokens, all accents migrated, accessible text shades
- [x] Task 06 — Brand mark (lens framing a profile) as SVG master; favicon.svg/.ico, apple-touch and PWA icons incl. maskable, web manifest, logo component and e-mail header updated
- [x] Task 07 — Data-driven dashboard: `GET /account/overview` (plan usage, stats, security, recent jobs/activity; RLS-tested on PostgreSQL), KPI tiles, usage meters, getting-started checklist (65 backend / 17 frontend tests)
- [x] Task 08 — Account settings: profile, password change, TOTP 2FA with server-rendered QR, per-device sign-out, data deletion and account deletion (`PATCH /auth/me`, `DELETE /auth/sessions/{id}`; 71 backend tests + browser E2E)
- [x] Task 09 — Consent page: active consents with revoke / revoke all (optional data deletion), append-only ledger view, grant form with live server-rendered statement preview (`POST /consent/preview`; 73 backend / 19 frontend tests + browser E2E)
- [x] Task 10 — Docker Compose stack (Postgres + RLS role, Redis, Mailpit, migrate, API, nginx web with strict CSP), non-root images; verified clean bootstrap, data migration and both browser E2E suites with zero CSP violations
- [x] Task 11 — E-mail address change: password-confirmed request, single-use link to the new address, masked notice to the old one, no account enumeration, all sessions revoked on confirm (`POST /auth/email-change`, `/confirm`; 81 backend / 19 frontend tests + browser E2E)
- [x] Task 12 — Platform adapter framework: registry, nine platform adapters with honest status + profile-URL recognition, website adapter (robots.txt-aware), SSRF-hardened fetcher, `GET /integrations` (55 new tests)
- [x] Task 13 — Agent orchestrator (consent, discovery, platform, cross-link, verification agents), Celery worker + beat with atomic claim, resumable steps, retries with backoff, time limits, cancellation and sweeper; discovery and profiles API (156 backend tests incl. PostgreSQL RLS worker path + live Compose run)
- [x] Task 14 — Discovery UI: job list, new-discovery form scoped to consent and plan with real integration status, live job page with results, evidence, sources and timeline (23 frontend tests + browser E2E on dev and Docker, 1280/390 px)
- [x] Task 15 — OAuth framework: YouTube and LinkedIn official sign-in (PKCE, sealed single-use state, browser-bound cookie, encrypted tokens), Integrations page, connected accounts as VERIFIED discovery evidence (167 backend + 25 frontend tests, browser E2E 1280/390 px; not yet tested with approved provider credentials)
- [x] Task 16 — YouTube Data API v3: channel lookup by handle with an API key; status becomes available only after a live health check (hourly + before jobs); handle matches stay UNCONFIRMED; key sent in a header only (183 backend tests, live invalid-key check against Google; not yet tested with an approved key)
- [x] Task 17 — Cross-link analysis: one profile per account (aliases, e.g. YouTube channel id + handle), reciprocal website links as strong evidence, one-way back-links as supporting only; UI separates proof from supporting evidence (197 backend + 26 frontend tests, live check on Docker with python.org)
- [x] Task 18 — User confirmation: confirm / reject / undo each result after the discovery finishes, evidence category kept on undo, audited and in recent activity, rejected results kept in a separate undoable list (204 backend + 29 frontend tests, live check on Docker 1280/390 px)

## In progress
- Phase 3 code is complete; live checks wait for approved credentials (YouTube API key, Google and LinkedIn OAuth clients). LinkedIn profile lookup needs partner approval.
- Phase 4 — verification: evidence engine, verification, user confirmation and duplicate merging are done.

## Pending (by phase)
- **Phase 3:** live tests with approved credentials; LinkedIn profile lookup (subject to partner approval).
- **Phase 5:** Results dashboard, PDF reports, e-mail notifications, history.
- **Phase 6:** Subscriptions, billing, admin dashboard, usage tracking.
- **Phase 7:** Security/performance testing, deployment, CI/CD, monitoring.

## Known issues
- None open.

## Fixed issues
- `CORS_ORIGINS` as a comma-separated value (as documented in `.env.example`) crashed settings loading; fixed on `fix/cors-origins-env` with a regression test.

## Required external API approvals
| Platform | Requirement | Status |
|---|---|---|
| Meta (Instagram, Facebook, Threads) | App Review for the relevant permissions; business verification | Not requested |
| LinkedIn | Partner program approval for profile APIs | Not requested |
| TikTok | Login Kit / Display API app approval | Not requested |
| YouTube (Google) | OAuth consent screen verification; API key | Not requested |
| X / Twitter | Paid API tier for user lookup | Not requested |
| Reddit | API app registration; commercial-use terms | Not requested |
| Pinterest | App approval for API access | Not requested |
| OpenAI | API key | Not configured |
| Payment provider (Stripe / Razorpay) | Account + webhook secret | Not configured |
