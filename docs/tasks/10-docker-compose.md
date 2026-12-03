# Task 10 — Docker Compose

- **Branch:** `feature/docker-compose`
- **Phase:** 1 — Foundation

## Delivered
- `docker-compose.yml` with `postgres`, `redis`, `mailpit`, a one-shot `migrate`, `api` and `web`,
  all with health checks and ordered start-up (migrate → api → web). See
  [docs/deployment/docker.md](../deployment/docker.md).
- `backend/Dockerfile` (Python 3.13 slim, non-root, healthcheck on `/api/health`) and
  `frontend/Dockerfile` (Node 24 build → `nginx-unprivileged`). Each has a `.dockerignore`.
- `frontend/nginx/`: SPA fallback, `/api` reverse proxy, security headers including a strict CSP,
  and long-term caching of hashed assets.
- `infrastructure/docker/postgres/init-app-role.sh` replaces `init.sql`. The restricted role's
  password now comes from `APP_DB_PASSWORD` instead of being hard-coded.
- The env templates are split: root `.env.example` for Compose, and `backend/.env.example` for
  running the API on the host. The old single file mixed the two, and its `localhost` values
  would have broken inside containers.
- `angular.json`: critical-CSS inlining is off in production builds (see below).

## Found and fixed
- **CSP vs. Angular critical CSS.** Browser tests with CSP-violation detection showed Angular's
  critical-CSS inlining adds an inline `<script>` (it switches the full stylesheet from
  `media="print"` to screen), which the CSP blocks on every page. Turning `inlineCritical` off
  removes the inline script without weakening the CSP; the stylesheet is about 7.5 kB gzipped.
- **Client-IP spoofing.** nginx overwrites `X-Forwarded-For` rather than appending to it. A forged
  header was confirmed to be ignored; the real address was recorded in the audit log.

## Verification
- `docker compose config` is valid; both images build.
- The existing development database was dumped (`pg_dump -Fc`) and restored into the Compose Postgres:
  8 users, migration head `0003`, 15 RLS policies. The hand-started `pf-*` containers are replaced,
  and their old volumes were left untouched.
- All services are healthy. Ports are published only on 127.0.0.1, and the API is not published.
- `curl` checks:
  - CSP and other headers on app responses;
  - `no-cache` on `index.html` and `immutable` on hashed assets;
  - deep links serve the SPA;
  - `/api/health` through the proxy;
  - spoofed `X-Forwarded-For` is ignored.
- Both browser end-to-end suites (settings: 12 steps; consent: 9 steps) pass against
  http://localhost:8080 with **zero CSP violations**. E-mail links point to `:8080`.
- **Clean bootstrap.** A throw-away second stack (`-p pf-fresh`, other ports) started from empty
  volumes:
  - the init script created the role (no BYPASSRLS);
  - all 3 migrations ran;
  - registration succeeded.
  The stack was then removed with `down -v`.
- The host workflow (`uvicorn` :8000 + `ng serve` :4300) still works against the Compose database.
