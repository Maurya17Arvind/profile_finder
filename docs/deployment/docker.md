# Running with Docker Compose

## Quick start
```bash
cp .env.example .env          # set SECRET_KEY and ENCRYPTION_KEY (generation commands inside)
docker compose up -d --build
```

| URL | What |
|---|---|
| http://localhost:8080 | The app (Angular, served by nginx; `/api` is proxied to the API) |
| http://localhost:8080/api/docs | API docs (Swagger UI) |
| http://localhost:8026 | Mailpit: every e-mail the app sends (verification, password reset) |

Stop with `docker compose down`. Add `-v` to also **delete all data** (database, Redis,
stored files).

## Services
| Service | Image | Notes |
|---|---|---|
| `postgres` | `postgres:17-alpine` | Volume `pgdata`. On first init, `infrastructure/docker/postgres/init-app-role.sh` creates the restricted `profilefinder_app` role (no superuser, **no BYPASSRLS**) with `APP_DB_PASSWORD`. |
| `redis` | `redis:7-alpine` | Append-only persistence, volume `redisdata`. Rate limiting and the Celery broker. |
| `mailpit` | `axllent/mailpit` | Development SMTP catcher. In a real deployment, point `SMTP_*` at a provider and drop this service. |
| `migrate` | `profilefinder-api` | One-shot `alembic upgrade head` as the schema owner, then exits. The API starts only after it succeeds. |
| `api` | `profilefinder-api` (`backend/Dockerfile`) | FastAPI as an unprivileged user, connected as the restricted role, so RLS is enforced. File storage on volume `storage`. **Not published**: reachable only through `web`. |
| `worker` | `profilefinder-api` | `celery worker` on queues `default` and `discovery` (concurrency 2). Runs discovery jobs and maintenance tasks as the restricted role. Health: `celery inspect ping`. Scale with `docker compose up -d --scale worker=N`. |
| `beat` | `profilefinder-api` | `celery beat`: the job sweeper every minute and the integration-status sync hourly. Run exactly **one**. |
| `web` | `profilefinder-web` (`frontend/Dockerfile`) | Multi-stage: Node builds Angular, then unprivileged nginx serves it on :8080 and reverse-proxies `/api`. |

A Celery `worker` service is added in Phase 2, when there is background work to run.

## Configuration
Compose reads `.env` next to `docker-compose.yml` (see `.env.example`). Hostnames inside the
Compose network (`postgres`, `redis`, `mailpit`) are fixed in `docker-compose.yml` and are not
configured. Published ports bind to `BIND_ADDRESS` (default `127.0.0.1`) and can be changed
(`WEB_PORT`, `POSTGRES_PORT`, `REDIS_PORT`, `MAILPIT_*`). If you change `WEB_PORT`, update
`FRONTEND_URL`/`CORS_ORIGINS` too, because e-mail links use `FRONTEND_URL`.

## Security notes
- **Same origin.** The browser only ever talks to `web`, so the `SameSite=Strict` HttpOnly refresh
  cookie works without CORS.
- **Client IP.** nginx *overwrites* `X-Forwarded-For` with the connecting address, and uvicorn
  trusts proxy headers. This is safe only because the API port is not published. A forged
  `X-Forwarded-For` was verified to be ignored, so the real client IP lands in the rate limiter,
  lockout and audit log. If another load balancer sits in front of `web`, configure nginx
  `real_ip` for it instead of trusting everything.
- **Headers** (app responses): a strict CSP with no third-party origins at all (`script-src 'self'`;
  styles allow `'unsafe-inline'` for Angular component styles; `img-src` allows `data:` for the
  2FA QR code), plus `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`
  and COOP. API responses keep the API's own headers. Angular's critical-CSS inlining is turned
  off because it injects an inline script, which the CSP would block.
- **Caching.** Content-hashed JS/CSS is cached for a year as `immutable`; `index.html` is `no-cache`.
- Both application containers run as non-root users. `.env` is gitignored.

## Developing with hot reload
Run only the infrastructure in Docker and the app on the host:
```bash
docker compose up -d postgres redis mailpit
cd backend && cp .env.example .env && .venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
cd frontend && npx ng serve --port 4300      # proxies /api to :8000
```
Both setups share the same database, so you can switch between them freely.
