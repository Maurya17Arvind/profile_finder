# Task 03 — Consent management, revocation & data deletion

- **Branch:** `feature/consent-management`
- **Phase:** 1 — Foundation

## Goal
Discovery may only run under explicit, scoped, time-limited consent that the user can
inspect and withdraw at any time. Withdrawal stops work immediately and can erase data.

## Delivered
| Area | Files |
|---|---|
| Endpoints `POST/GET /consent`, `POST /privacy/revoke`, `POST/GET /privacy/deletion-requests` | `backend/app/api/v1/consent.py` |
| Consent ledger logic + `validate_for_discovery` (used by the Consent Agent in Phase 2) | `backend/app/services/consent_service.py` |
| Deletion workflows (discovery data / all personal data / account) | `backend/app/services/deletion_service.py` |
| Object storage abstraction (local + S3 with SSE-KMS) | `backend/app/services/storage.py` |
| Schemas with attestation rules | `backend/app/schemas/consent.py` |
| Migration 0003 — trigger fix (see Known issues fixed) | `backend/migrations/versions/20261203_0003_fix_ledger_purge_trigger.py` |

## Rules enforced
- Grant requires a verified e-mail and two explicit attestations (identity/authorisation and lawful use).
- `authorized_subject` grants require an `authorization_reference` describing how the subject authorised the search.
- Scope = explicit list of social platforms (`website` is an identifier, not a platform); `allow_photo_analysis` defaults to **false**.
- Expiry 1–365 days (default 90). The server writes the human-readable statement the user agreed to, including the no-facial-recognition clause and policy version.
- The ledger is append-only: revocation is a new `revoked` row pointing at the grant.
- `validate_for_discovery` rejects: unknown/other-user consent (`consent_not_found`), revoked (`consent_revoked`), expired (`consent_expired`), platforms outside scope (`consent_scope_exceeded`).
- Revocation cancels every `queued`/`running` job under that consent (job event written, Celery revoke attempted; workers also re-check consent between steps).
- `delete_data: true` on revoke, or a deletion request, erases jobs, profiles, evidence, events, reports **and their stored files**.
- Account deletion requires the password, revokes consents, deletes all data, redacts personal fields in the consent ledger, anonymises and disables the account and invalidates all tokens.

## Tests (57 passing in total)
- `tests/test_consent.py` (19): grant, validation matrix, authorised-subject rule, overview, scope/expiry/revocation checks, job cancellation, revoke-all, data + file deletion, cross-tenant revoke blocked, account deletion, all-personal-data deletion.
- `tests/test_postgres_api.py` adds consent/revoke isolation and ledger redaction on real PostgreSQL.

## Known issues fixed during this task
- **Ledger purge trigger discarded UPDATEs** (found by the PostgreSQL test, invisible on SQLite):
  the 0002 trigger returned `COALESCE(OLD, NEW)`, and returning `OLD` from a BEFORE UPDATE trigger drops the change. Fixed in migration 0003.
- Alembic now reads `MIGRATION_DATABASE_URL` from `.env` as well as the process environment.
