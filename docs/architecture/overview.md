# ProfileFinder AI — Architecture Overview

ProfileFinder AI helps a person discover and organise **their own** publicly available
social media accounts (or those of someone who has explicitly authorised them), using
consent-gated, platform-approved data sources only.

## Layers

```
 Angular frontend (standalone components, signals, Material + Tailwind)
        │  REST / JSON over HTTPS  (/api/v1/...)
        ▼
 FastAPI backend  ── auth, consent, discovery, profiles, reports, billing, admin
        │
        ├── AI agent orchestrator  (backend/app/agents)
        │      Consent → Discovery → Platform Integration → Cross-Link → Verification → Report
        │
        ├── Discovery engine + platform adapters  (backend/app/integrations)
        │
        ▼
 Celery workers (Redis broker)  ── long-running discovery, PDF generation, e-mail, deletion
        │
        ▼
 PostgreSQL (RLS, UUID PKs, JSONB)   Redis   AWS S3 (encrypted uploads + reports)
```

## Key design decisions

| Decision | Rationale |
|---|---|
| Synchronous SQLAlchemy 2.0 in FastAPI and Celery | One data-access code path shared by API and workers; FastAPI runs sync endpoints in a threadpool. |
| Postgres Row-Level Security keyed on `app.current_user_id` | Defence in depth: even a missing `WHERE user_id = ...` cannot leak another tenant's rows. Application-level filtering is still always applied. |
| Append-only consent records | Consent history is immutable; revocation is a new `revoked` record, enforced by a DB trigger. |
| JWT access token (short-lived) + rotating refresh token in an httpOnly `SameSite=Strict` cookie | Access token never persisted in browser storage; refresh token rotation detects reuse. |
| Ownership classification uses fixed evidence categories | `VERIFIED`, `STRONG_CROSS_LINK`, `USER_CONFIRMED`, `UNCONFIRMED`, `UNAVAILABLE`. No numeric identity score, no facial analysis. |
| Adapter registry for platforms | New platforms are added by registering an adapter; the orchestrator never changes. |

## Privacy invariants (enforced in code and tests)

1. No facial recognition, face embeddings, reverse image search, or biometric matching.
2. Uploaded photographs are temporary: stored encrypted with a short TTL and deleted automatically.
3. Discovery only runs with an active, unexpired, unrevoked consent record covering the requested scope.
4. Integrations that are not approved/configured report `UNAVAILABLE` — results are never fabricated.
5. Administrators see aggregates and audit logs, never OAuth tokens or photographs.

See `docs/tasks/` for the task-by-task implementation log.
