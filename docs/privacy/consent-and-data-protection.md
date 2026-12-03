# Privacy — Consent & Data Protection

ProfileFinder AI is designed for India's Digital Personal Data Protection Act, 2023 (DPDP)
and general privacy-by-design principles. This page describes what the software does; it is
not legal advice.

## Purpose limitation
The only purpose is helping a person find and organise **their own** public profiles, or
those of someone who explicitly authorised them. Every discovery job is bound to one consent
record and may only touch the platforms listed in that consent's scope.

## Consent (DPDP s.6)
| Requirement | Implementation |
|---|---|
| Free, specific, informed, unambiguous | Explicit attestations; server-generated statement listing platforms and limits; nothing pre-ticked. |
| Itemised notice | Statement includes platforms, photo rules, the right to revoke and the policy version. |
| Withdrawal as easy as giving | One call / one button: `POST /api/v1/privacy/revoke`. |
| Effect of withdrawal | Outstanding jobs cancelled immediately; optional erasure of data collected under that consent. |
| Record of consent | Append-only `consent_records` ledger (DB trigger blocks UPDATE/DELETE) with timestamp, policy version, IP and user-agent. |

## Data principal rights (DPDP s.11–13)
| Right | Endpoint |
|---|---|
| Access consent records | `GET /api/v1/consent` |
| Withdraw consent | `POST /api/v1/privacy/revoke` |
| Erasure — discovery data | `POST /api/v1/privacy/deletion-requests {"scope":"discovery_data"}` |
| Erasure — all personal data | `... {"scope":"all_personal_data"}` |
| Erasure — account | `... {"scope":"account","password":"..."}` |
| Status of erasure requests | `GET /api/v1/privacy/deletion-requests` |

## Photographs
- Never used for facial recognition, face embeddings, reverse image search or identity matching.
- Only accepted when the consent scope has `allow_photo_analysis = true`.
- Stored encrypted and deleted automatically after a short TTL (upload pipeline arrives in Phase 2).

## Retention
| Data | Retention |
|---|---|
| Discovery jobs, results, reports | Until the user deletes them, revokes consent with deletion, or deletes the account. |
| Uploaded photographs | Temporary (hours), auto-deleted. |
| Consent ledger | Kept as proof of lawful processing; personal fields redacted on account deletion. |
| Audit logs | Kept for security; contain no secrets, tokens or photographs. |

## Security measures
Tenant isolation through PostgreSQL Row-Level Security, Argon2id passwords, encrypted OAuth
tokens and MFA secrets (Fernet / managed keys), rate limiting, CSRF defences and audit logging.
See `docs/architecture/overview.md`.
