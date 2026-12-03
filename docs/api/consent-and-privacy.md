# API — Consent & Privacy

All endpoints require `Authorization: Bearer <access_token>`.

## `POST /api/v1/consent` → 201 `ConsentRecord`
Requires a verified e-mail.
```json
{
  "subject_relationship": "self",            // or "authorized_subject"
  "subject_name": "Alice Example",
  "scope": { "platforms": ["youtube", "linkedin"], "allow_photo_analysis": false },
  "expires_in_days": 90,                     // 1..365
  "confirms_identity_or_authorization": true,
  "confirms_lawful_use": true,
  "authorization_reference": null            // required for authorized_subject
}
```

## `POST /api/v1/consent/preview` → 200 `ConsentPreview`
Body: the same as `POST /consent` without the two `confirms_*` attestations. Returns
`{statement, policy_version, expires_at}`: the exact statement a grant with this scope would
record. Nothing is stored. The UI shows it before the user attests, so the wording has a
single source of truth on the server. Validation (e.g. `authorization_reference` for an
authorised subject) is identical to a grant.

## `GET /api/v1/consent` → 200
```json
{ "active": [ConsentRecord], "history": [ConsentRecord], "policy_version": "2026-12-01" }
```

## `POST /api/v1/privacy/revoke` → 200
```json
{ "consent_id": "uuid | null (null = all active)", "delete_data": false, "reason": "optional" }
```
Response: `{ "revoked_consent_ids": [...], "cancelled_job_ids": [...], "deletion_request_id": "uuid|null" }`.
`404 consent_not_active` if nothing to revoke.

## `POST /api/v1/privacy/deletion-requests` → 201 `DeletionRequest`
```json
{ "scope": "discovery_data | all_personal_data | account", "reason": "optional", "password": "required for account" }
```

## `GET /api/v1/privacy/deletion-requests` → 200 `DeletionRequest[]`

### Consent error codes
`consent_not_found` (404), `consent_revoked` (403), `consent_expired` (403),
`consent_scope_exceeded` (403, `details.platforms`), `consent_not_active` (404), `invalid_password` (400).
