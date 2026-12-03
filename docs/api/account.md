# Account API

All endpoints require `Authorization: Bearer <access token>`.

## `GET /api/v1/account/overview`
Dashboard aggregate for the signed-in user.

```json
{
  "user": { "id": "…", "email": "…", "full_name": "…", "mfa_enabled": false, "…": "…" },
  "plan": {
    "plan_id": "free", "plan_name": "Free", "status": "active",
    "jobs_used": 0, "jobs_limit": 3,
    "connected_accounts_used": 0, "connected_accounts_limit": 2,
    "platforms_per_job": 3,
    "period_start": "2026-12-01T00:00:00Z", "resets_at": "2027-01-01T00:00:00Z"
  },
  "stats": {
    "discovery_jobs": 0, "profiles_found": 0, "profiles_confirmed": 0,
    "profiles_pending_review": 0, "active_consents": 0, "connected_accounts": 0, "reports_ready": 0
  },
  "security": { "email_verified": true, "mfa_enabled": false, "active_sessions": 1, "last_login_at": "…" },
  "recent_jobs": [],
  "recent_activity": [{ "id": "…", "action": "auth.login", "created_at": "…", "ip_address": "127.0.0.1" }]
}
```

`recent_activity` only includes user-facing audit actions (sign-ins, password/MFA changes,
consent and deletion events). Internal fields such as audit `details` and user agents are not exposed.
