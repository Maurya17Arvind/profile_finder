# API — Connected accounts (`/api/v1/oauth`)

Users connect **their own** accounts through each platform's official sign-in (OAuth 2.0 authorization code flow, with PKCE where the platform supports it). A connected account is the strongest ownership evidence: its profile is `VERIFIED`, and links the owner published on it become `STRONG_CROSS_LINK` evidence in discoveries.

| Method | Path | Auth | Success |
|---|---|---|---|
| GET | `/oauth/accounts` | user | `200 ConnectedAccountOut[]` (active accounts only) |
| POST | `/oauth/{platform}/connect` | verified user | `200 {"authorization_url": "..."}` + `pf_oauth` cookie |
| GET | `/oauth/{platform}/callback` | – (state + cookie) | `302` to the Integrations page |
| DELETE | `/oauth/{platform}/disconnect` | user | `200 {"message": "..."}` |

```json
{ "id": "…", "platform": "youtube", "username": "@janevlogs", "display_name": "Jane Vlogs",
  "profile_url": "https://www.youtube.com/@janevlogs", "links": ["https://instagram.com/janedoe"],
  "scopes": ["https://www.googleapis.com/auth/youtube.readonly"], "status": "active",
  "created_at": "…", "updated_at": "…" }
```
Tokens are never returned. They are stored encrypted (Fernet) and deleted on disconnect.

## Providers

| Platform | Settings | Scopes | Reads | Notes |
|---|---|---|---|---|
| YouTube | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | `youtube.readonly` | `channels?part=snippet&mine=true`: own channel name, handle and the links in its description | `no_channel` if the Google account has no channel |
| LinkedIn | `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET` | `openid profile` | `/v2/userinfo`: own name | No profile URL is shared, so the account proves identity but cannot be matched to a profile. No PKCE. |

A provider is offered only when its credentials are set (`connect_available` in `GET /integrations`); otherwise `connect` returns `404 oauth_not_available`. Register the redirect URI `{OAUTH_REDIRECT_BASE_URL or FRONTEND_URL}/api/v1/oauth/{platform}/callback` with the platform.

**Status:** the flow is covered by tests against a mocked provider and by a browser check up to Google's sign-in page. Neither provider has been tested with approved production credentials yet, so neither is claimed to work end to end.

## Flow and protections
1. `connect` checks the plan's connected-account limit (`403 plan_limit_connected_accounts`), creates a random nonce and PKCE verifier, and seals `{user, platform, nonce, verifier}` into the `state` with Fernet (10-minute TTL). The state is opaque: it reveals neither the user id nor the verifier.
2. The response sets `pf_oauth` = sha256(nonce): HttpOnly, `SameSite=Lax`, path `/api/v1/oauth`, 10 minutes. This binds the callback to the browser that started it (login-CSRF protection).
3. The callback rejects a state that is expired, tampered with, for another platform, without the matching cookie, or **already used** (single use via Redis `SET NX`), with `invalid_state`.
4. The code is exchanged, only the signed-in account's own identity is read, and the account is upserted with encrypted tokens.
5. The browser is redirected to `/app/integrations?connected={platform}` or `?oauth_error={code}&platform={platform}`, and the cookie is cleared.

Error codes: `denied` (user cancelled), `invalid_state`, `exchange_failed`, `identity_failed`, `provider_unreachable`, `no_channel`, `not_configured`, `limit_reached`. Provider internals are never passed to the browser.

`disconnect` revokes the token at the platform (best effort), then deletes the stored account and tokens. Profiles already found stay until the discovery is deleted.

Audit events: `oauth.connect_started`, `oauth.connect_declined`, `oauth.account_connected`, `oauth.account_disconnected` (the last two appear in the dashboard activity feed).

## In discoveries
When a job is created and the user has active connected accounts on the selected platforms, the first step is **Your connected accounts** (`accounts`). It makes no network calls:
- each account with a profile URL becomes a profile with `oauth_connection` evidence (`VERIFIED`);
- each link published on it that points to a profile on a selected platform becomes `verified_account_link` evidence (`STRONG_CROSS_LINK`), with the account's URL as the source;
- links to other platforms are counted in a note and not stored.
