# Task 04 — Angular frontend foundation, landing & authentication UI

- **Branch:** `feature/frontend-foundation`
- **Phase:** 1 — Foundation

## Goal
A production-grade Angular shell: theming, layouts, secure API communication, route
protection, the public landing page and every authentication screen wired to the real API.

## Stack
Angular 22 (standalone components, signals, zoneless, new control flow), Angular Material 22
(M3 theme: blue primary / violet tertiary), Tailwind CSS v4 (PostCSS), `@lucide/angular`
(the signal-based Lucide package; the older `lucide-angular` does not support Angular 22),
RxJS, Vitest.

## Delivered
| Area | Files |
|---|---|
| App config: router (input binding, anchor scrolling), HttpClient + interceptor, session restore on start-up | `frontend/src/app/app.config.ts`, `app.routes.ts` |
| Auth state (signals, in-memory access token, single-flight refresh) | `core/auth/auth.service.ts` |
| Interceptor: Bearer + `X-Requested-With` + credentials on API calls only, one refresh-and-retry on 401, redirect on failure | `core/interceptors/auth.interceptor.ts` |
| Guards: `authGuard`, `guestGuard`, `roleGuard` | `core/guards/auth.guards.ts` |
| Typed API models + error parsing (field errors mapped onto form controls) | `core/models/`, `core/services/api-error.ts` |
| Layouts: auth split-screen, main layout (responsive `mat-sidenav`, sidebar, navbar with account menu) | `layout/` |
| Landing: hero, introduction, how it works, features, platforms (with honest approval requirements), pricing (from API, INR/USD toggle), FAQ, CTA, legal footer | `features/landing/` |
| Legal pages: terms, privacy, acceptable use | `features/landing/legal.routes.ts` |
| Auth pages: login (+ MFA step, resend verification, lockout help), register (+ strength meter, check-inbox state), verify e-mail, forgot password, reset password | `features/authentication/` |
| Shared: logo, alert, 404, password validators | `shared/` |
| Backend: public plan catalogue `GET /api/v1/public/plans` loaded from `backend/config/plans.json` (prices are config, not code) | `backend/app/api/v1/public.py`, `backend/app/core/plans.py` |

## Security notes
- The access token lives only in memory, never in `localStorage`. The refresh token is an HttpOnly cookie the browser sends only to `/api/v1/auth`.
- The interceptor only touches same-origin `/api/v1` URLs, so tokens never reach third-party hosts.
- `returnUrl` after login is restricted to internal paths (open-redirect protection).
- The dev server proxies `/api` (`proxy.conf.json`), so the app is same-origin in development as it is in production.
- Features from later phases show in the sidebar as disabled "Soon" items, not links to empty pages.

## Tests
- Frontend (Vitest, 11): login state, MFA branch, bearer only on API URLs, refresh-and-retry, single-flight refresh, logout on failed refresh, no refresh loop on login 401, guards, password validators.
- Backend: plan catalogue test (58 backend tests in total, all passing).

## Verification performed
- `ng build` (production): no errors or warnings. Initial bundle ≈ 481 kB raw / 114 kB transferred.
- Live: backend on PostgreSQL plus `ng serve --port 4300`. Through the dev proxy: register → verify → login (HttpOnly cookie, `Path=/api/v1/auth`) → refresh → `/me` → logout → refresh rejected (401).
- Headless-browser screenshots of the landing and register pages checked visually; one layout bug (hero button icon wrapping) found and fixed.

## Run locally
```bash
cd frontend && npm install
npx ng serve --port 4300     # proxies /api to http://localhost:8000
npx ng test --watch=false
```
