# Task 15 — OAuth framework and connected accounts

- **Branch:** `feature/oauth-framework`
- **Phase:** 3 — Official integrations (first task)

## Scope
Users can connect their own accounts through a platform's official sign-in. A connected account is the strongest ownership evidence and feeds discovery. Providers: **YouTube** (Google OAuth, `youtube.readonly`) and **LinkedIn** (OpenID Connect). Each is offered only once approved client credentials are configured. **Neither has been tested with approved production credentials yet**, so neither is claimed to work end to end.

API reference: [docs/api/oauth.md](../api/oauth.md).

## Backend
- `app/integrations/oauth/`: `OAuthProvider` contract (`credentials`, `authorize_params`, `exchange`, `identity`, `revoke`), `OAuthError(code)`, `TokenSet`, `OAuthIdentity`; `YouTubeOAuth` and `LinkedInOAuth` providers with a registry.
- `app/services/oauth_service.py` and `app/api/v1/oauth.py`: `GET /oauth/accounts`, `POST /oauth/{platform}/connect`, `GET /oauth/{platform}/callback`, `DELETE /oauth/{platform}/disconnect`.
  - Authorization code flow with PKCE (S256), a Fernet-sealed opaque `state` with a 10-minute TTL, single use through `app/core/once.py` (Redis `SET NX`, in-memory fallback), and a browser-binding `pf_oauth` cookie (sha256 of the nonce, HttpOnly, SameSite=Lax).
  - Tokens are stored encrypted, never returned, revoked (best effort) and deleted on disconnect.
  - Plan limit on connected accounts; rate-limited connect; audit events `oauth.*`.
- `app/security/encryption.py`: `seal` / `unseal` (JSON in Fernet, `decrypt_at_time` for the TTL).
- Migration `0004`: `connected_accounts.links` (JSONB, default `[]`), the links the owner published on the account.
- `GET /integrations` gains `connect_available`, `connect_reads` and `connect_note`.
- Discovery: `app/integrations/connected.py` (`ConnectedAccountsSource`) is a new first step, **Your connected accounts**, added when the user has active accounts on the selected platforms. Accounts become `VERIFIED` profiles; their in-scope links become `STRONG_CROSS_LINK` profiles with `verified_account_link` evidence. It makes no network calls.
- Fix: the platform agent's outbound throttle now skips sources without a platform. The browser check found this; the unit tests had rate limiting off.
- `oauth.account_connected` and `oauth.account_disconnected` are shown in the dashboard activity feed.

## Frontend
- `/app/integrations` (`features/integrations/`): the sidebar entry is live.
  - **Connected accounts**: verified badge, profile link, published links, connected date and **Disconnect** (with confirmation).
  - **Platforms**: each platform's real status and reason. **Connect** appears only where official sign-in is configured, with exactly what it reads shown first.
  - Readable notices for `?connected=` and every `?oauth_error=` code.
- `OAuthService` and `oauthErrorMessage` (with a spec); `ConnectedAccount` and `ConnectStart` models; activity labels for connect and disconnect.

## Configuration
`OAUTH_REDIRECT_BASE_URL` (defaults to `FRONTEND_URL`), `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`, and `LINKEDIN_CLIENT_ID` / `LINKEDIN_CLIENT_SECRET` are in both `.env.example` files and in `docker-compose.yml`. The redirect URI to register is `<base>/api/v1/oauth/<platform>/callback`.

## Tests
- Backend: 167 tests pass, including the Postgres RLS suite (`test_oauth_connect_on_postgres`). `tests/test_oauth.py` covers:
  - PKCE and an opaque state;
  - the callback rejecting a wrong cookie, replay, expiry, tampering and a wrong platform;
  - a declined sign-in;
  - encrypted tokens;
  - disconnect and revoke;
  - the plan limit and tenant isolation;
  - the connected-accounts discovery step with rate limiting on.
- Frontend: 25 unit tests pass; the production build is clean.
- Browser end-to-end at 1280 px and 390 px. The API used dummy Google credentials and stopped at Google's sign-in page. The run covered:
  - empty state, and Connect shown only for YouTube;
  - the authorization request (S256, opaque state, HttpOnly cookie);
  - forged and declined callbacks;
  - a seeded connected account's display;
  - a real worker discovery with the account `VERIFIED` and its X link `STRONG_CROSS_LINK`;
  - disconnect, the activity feed entry, and zero page or CSP errors.

## Not done (needs approval)
- A live sign-in with approved Google or LinkedIn credentials.
- Google OAuth consent screen verification for `youtube.readonly`.
