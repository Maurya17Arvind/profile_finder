# Task 01 — Backend foundation, database schema & Row-Level Security

- **Branch:** `feature/backend-foundation`
- **Phase:** 1 — Foundation

## Goal
A runnable FastAPI service with environment-based configuration, the complete PostgreSQL
schema, Alembic migrations, tenant isolation via RLS and the core security primitives.

## Delivered
| Area | Files |
|---|---|
| Config (pydantic-settings, refuses to boot in prod without secrets) | `backend/app/core/config.py` |
| Engine/session, tenant + system RLS context | `backend/app/core/database.py` |
| Uniform error envelope `{"error": {code, message, details}}` | `backend/app/core/errors.py`, `backend/app/main.py` |
| Security headers, CORS, `/api/health`, OpenAPI at `/api/docs` | `backend/app/main.py` |
| Models: users, user_sessions, consent_records, uploads, discovery_jobs, job_events, connected_accounts, discovered_profiles, profile_evidence, reports, subscriptions, platform_integrations, audit_logs, deletion_requests | `backend/app/models/` |
| Argon2id password hashing, JWT/purpose tokens, Fernet (MultiFernet, key rotation) | `backend/app/security/` |
| Migration 0001 — schema (UUID PKs, FKs, indexes, JSONB) | `backend/migrations/versions/20261203_0001_initial_schema.py` |
| Migration 0002 — RLS, append-only ledgers, app-role grants | `backend/migrations/versions/20261203_0002_row_level_security.py` |
| Restricted runtime DB role | `infrastructure/docker/postgres/init-app-role.sh` |

## How tenant isolation works
1. The API connects as `profilefinder_app` (`NOSUPERUSER NOBYPASSRLS`).
2. Every tenant table has `FORCE ROW LEVEL SECURITY` and policy
   `app_rls_bypass() OR <owner_col> = app_current_user_id()`.
3. `set_tenant(db, user_id)` stores the tenant on the session; an `after_begin` listener
   applies it with `set_config(..., true)` (transaction-local) on **every** transaction,
   so it survives mid-request commits and never leaks across pooled connections.
4. Trusted paths (login lookup, workers, admin aggregates) use `set_system_context`.
5. `consent_records` and `audit_logs` reject UPDATE/DELETE via trigger unless the
   deletion workflow explicitly sets `app.allow_ledger_purge = on`.

## Tests (12 passing)
- `tests/test_foundation.py` — health, security headers, hashing, tokens (purpose/expiry), encryption tamper detection, model persistence.
- `tests/test_postgres_rls.py` — against real PostgreSQL as the restricted role:
  tenant sees only own rows, no-context sees nothing, context survives commit,
  cross-tenant INSERT rejected, consent ledger UPDATE/DELETE rejected.

## Verification performed
- `alembic upgrade head` → `downgrade base` → `upgrade head` on PostgreSQL 17.
- `pytest` (SQLite + PostgreSQL), `ruff check`.

## Run locally
```bash
cd backend
py -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt
MIGRATION_DATABASE_URL=postgresql+psycopg://profilefinder:profilefinder@localhost:5433/profilefinder .venv/Scripts/alembic upgrade head
PG_TEST_OWNER_URL=... PG_TEST_APP_URL=... .venv/Scripts/python -m pytest
```
