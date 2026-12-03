# Task 08 — Account settings

- **Branch:** `feature/account-settings`
- **Phase:** 1 — Foundation

## Scope
`/app/settings` has three tabs (lazy-loaded child routes): **Profile**, **Security** and **Privacy & data**.
The sidebar and the account menu already linked here.

## Backend
| Endpoint | Purpose |
|---|---|
| `PATCH /auth/me` | Update `full_name` (whitespace normalised). E-mail and role are ignored. Audited as `account.profile_updated`. |
| `DELETE /auth/sessions/{id}` | Sign out one device. Only the owner's unrevoked sessions are visible; others return 404. Revoking the current session also clears the refresh cookie. Audited as `auth.session_revoked`. |
| `POST /auth/mfa/setup` | Now also returns `qr_svg`, a QR code rendered server-side with `segno` (new dependency), so the TOTP secret is never sent to an external QR service. |

Both new audit actions show in the dashboard activity feed. The `deletion_service` docstring was
corrected: `all_personal_data` does not end sessions; only account deletion does.

## Frontend
- **Profile**: avatar and member-since date, editable full name (dirty-aware save/cancel), read-only verified e-mail.
- **Security**:
  - Change password: current, new and confirm fields with the shared policy validators. Success signs out everywhere and explains why on the sign-in page.
  - Two-factor authentication: set up with the QR code, a grouped manual key with copy, and code verification. Turning it off needs password + code.
  - Signed-in devices: readable device names (the raw user agent is never shown), "This device" badge, per-device sign-out with confirmation, and "Sign out everywhere".
- **Privacy & data**:
  - Consent summary linking to the consent page.
  - *Delete discovery data* and *Delete all personal data*, with confirmation dialogs whose text matches exactly what the backend removes.
  - Deletion history table.
  - Danger zone: account deletion requires the password and an explicit "I understand" checkbox, with an optional reason.
- Shared: `PrivacyService`, `ConfirmDialog`/`confirmAction()`, `.pf-danger` button styles, new
  `AuthService` methods (`updateProfile`, `changePassword`, `sessions`, `revokeSession`,
  `logoutEverywhere`, `mfaSetup/Enable/Disable`, `endSession(reason)`). The login page shows a notice for
  `?reason=password-changed | signed-out-all | device-signed-out | account-deleted`.

## Tests
- Backend `tests/test_account_settings.py` (6): profile update/validation/immutable fields, revoking another
  vs the current session, cross-user session isolation, MFA QR code. 71 tests pass in total, including PostgreSQL.
- Browser end-to-end run against the live dev stack (throw-away user, 12 steps, all passing):
  1. Profile save.
  2. MFA enable: a wrong code is rejected, then the right code is accepted.
  3. Second-device sign-in with 2FA.
  4. Revoking that device; it is then bounced to sign-in.
  5. Discovery-data deletion, which appears in the history.
  6. Password change: a wrong current password is rejected, then the change succeeds and signs out.
  7. MFA disable.
  8. Account deletion: the checkbox and password are enforced, and the account can no longer sign in.
  9. No uncaught page errors.
- Checked visually at 1440 px and 390 px widths.

## Not included
- Changing the e-mail address. It needs a re-verification flow and is noted as pending.
