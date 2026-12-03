# API — Authentication (`/api/v1/auth`)

Interactive OpenAPI docs are served by the backend at `/api/docs` (Swagger UI) and `/api/redoc`.

All errors use the envelope:
```json
{ "error": { "code": "invalid_credentials", "message": "Invalid e-mail or password", "details": null } }
```

| Method | Path | Auth | Body | Success |
|---|---|---|---|---|
| POST | `/register` | – | `full_name, email, password, confirm_password, accept_terms` | `201 {message}` |
| POST | `/verify-email` | – | `token` | `200 {message}` |
| POST | `/resend-verification` | – | `email` | `202 {message}` |
| POST | `/login` | – | `email, password` | `200 AuthResponse` (sets refresh cookie) or `{mfa_required: true, mfa_token}` |
| POST | `/login/mfa` | – | `mfa_token, code` | `200 AuthResponse` |
| POST | `/refresh` | refresh cookie + `X-Requested-With` | – | `200 AuthResponse` (rotates cookie) |
| POST | `/logout` | refresh cookie + `X-Requested-With` | – | `200 {message}` |
| POST | `/logout-all` | Bearer | – | `200 {message}` |
| POST | `/forgot-password` | – | `email` | `202 {message}` |
| POST | `/reset-password` | – | `token, password, confirm_password` | `200 {message}` |
| GET | `/me` | Bearer | – | `200 UserOut` |
| PATCH | `/me` | Bearer | `full_name` (e-mail and role are not editable) | `200 UserOut` |
| POST | `/change-password` | Bearer | `current_password, new_password` | `200 {message}` |
| GET | `/sessions` | Bearer | – | `200 SessionOut[]` |
| DELETE | `/sessions/{id}` | Bearer | – | `200 {message}`: signs that device out (clears the cookie if it is the current one); `404 session_not_found` for unknown, revoked or other users' sessions |
| POST | `/mfa/setup` | Bearer | – | `200 {secret, otpauth_uri, qr_svg}`: `qr_svg` is a server-rendered SVG data URI, so the secret never goes to a third-party QR service |
| POST | `/mfa/enable` | Bearer | `code` | `200 {message}` |
| POST | `/mfa/disable` | Bearer | `password, code` | `200 {message}` |

`AuthResponse`:
```json
{ "access_token": "eyJ...", "token_type": "bearer", "expires_in": 900,
  "user": { "id": "uuid", "email": "...", "full_name": "...", "role": "user",
            "is_email_verified": true, "mfa_enabled": false, "created_at": "...", "last_login_at": "..." },
  "mfa_required": false, "mfa_token": null }
```

Error codes: `validation_error` (422), `invalid_credentials` (401), `email_not_verified` (403),
`account_locked` (403), `invalid_token` (400/401), `invalid_refresh_token` (401),
`csrf_check_failed` (403), `invalid_mfa_code` (400/401), `invalid_password` (400), `session_not_found` (404),
`rate_limited` (429).
