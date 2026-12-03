# Task 09 — Consent page

- **Branch:** `feature/consent-page`
- **Phase:** 1 — Foundation

## Scope
`/app/consent` (already linked from the sidebar, account menu, dashboard and settings) and
`/app/consent/new`. Consent is the gate for every future discovery, so the page focuses on:
- what exactly is being agreed to;
- for whom and on which platforms;
- revocation in one step.

## Backend
- New `POST /consent/preview` returns the exact statement a grant would record, and stores nothing.
- `ConsentGrantRequest` is split into `ConsentDraft` (scope and subject, plus the
  authorised-subject reference rule) and `ConsentGrantRequest(ConsentDraft)` (adds the two
  attestations). `build_statement` accepts a draft. Grant behaviour is unchanged.
- Tests (2 new, 73 total): the preview equals the statement the grant then records, nothing is
  stored, authentication is required, and the authorised-subject reference is enforced.

## Frontend (`features/consent/`)
- **Consent list:**
  - Active consent cards: subject, relationship, platform chips, photo rule, granted/expiry dates. The expiry turns amber within 14 days.
  - The signed statement is in an expandable section.
  - Per-consent **Revoke** and **Revoke all**, with an empty state.
  - **Consent ledger:** the full append-only history, including Terms and Privacy Policy acceptance. Each grant shows a derived *Active / Revoked / Expired* state.
- **Revoke dialog:** explains that revoking is immediate and that queued or running jobs are cancelled. Deleting the data gathered under the consent is optional, and there is an optional reason. The result is summarised, e.g. "1 consent revoked · gathered data deleted".
- **Grant form**, in four sections:
  1. Whose profiles: radio cards for self or authorised subject. The name is prefilled for self. An authorised subject requires a description of the authorisation.
  2. Platforms: a checkbox grid with select all/clear. A note says consent never bypasses platform approval.
  3. Options: optional photo (with explicit "no facial recognition" wording) and duration of 30/90/180/365 days, showing the expiry date.
  4. Review: a **live server-rendered statement preview** (debounced) and the two attestations, worded for self or authorised subject.
- `consent-utils.ts` derives grant status and days remaining (unit-tested).

## Verification
- Frontend tests: 19 passing. Production build is clean.
- Browser end-to-end run against the live stack (throw-away user), all steps passing:
  1. The sidebar link reaches the empty state.
  2. Validation: platform and attestations are required.
  3. The live preview appears.
  4. A self grant succeeds.
  5. An authorised-subject grant is blocked until a reference is entered, and the preview includes it.
  6. Revoke-with-deletion works and the ledger statuses update.
  7. The dashboard activity shows the consent events.
  8. Revoking the last consent returns to the empty state.
  9. No page errors.
- Checked at 1280 px and 390 px (the platform grid drops to one column below 400 px).
- Fixed during testing: a relative `routerLink` from the empty-path child route resolved to
  the wrong URL, so the links are now absolute. A stale form error now clears on edit.
