# Task Log

Every development task is done on its own git branch, documented here, and merged into
`develop` with a merge commit once its tests pass.

| # | Task | Branch | Phase | Status |
|---|------|--------|-------|--------|
| 00 | [Project structure & architecture](00-project-structure.md) | `chore/project-structure` | 1 | Done |
| 01 | [Backend foundation, schema & RLS](01-backend-foundation.md) | `feature/backend-foundation` | 1 | Done |
| 02 | [Authentication](02-authentication.md) | `feature/authentication` | 1 | Done |
| 03 | [Consent management, revocation & deletion](03-consent-management.md) | `feature/consent-management` | 1 | Done |
| 04 | [Angular foundation, landing & auth UI](04-frontend-foundation.md) | `feature/frontend-foundation` | 1 | Done |
| 05 | [Brand colour palette](05-brand-palette.md) | `feature/theme-palette` | 1 | Done |
| 06 | [Logo, favicon & app icons](06-brand-logo.md) | `feature/brand-logo` | 1 | Done |
| 07 | [Dashboard](07-dashboard.md) | `feature/dashboard` | 1 | Done |
| 08 | [Account settings](08-account-settings.md) | `feature/account-settings` | 1 | Done |
| 09 | [Consent page](09-consent-page.md) | `feature/consent-page` | 1 | Done |
| 10 | [Docker Compose](10-docker-compose.md) | `feature/docker-compose` | 1 | Done |
| 11 | [E-mail address change](11-email-change.md) | `feature/email-change` | 1 — Foundation | Done |
| 12 | [Platform adapter framework](12-platform-adapters.md) | `feature/platform-adapters` | 2 — AI engine | Done |
| 13 | [Agent orchestrator, Celery and discovery API](13-discovery-engine.md) | `feature/discovery-engine` | 2 — AI engine | Done |
| 14 | [Discovery UI](14-discovery-ui.md) | `feature/discovery-ui` | 2 — AI engine | Done |
| 15 | [OAuth framework and connected accounts](15-oauth-framework.md) | `feature/oauth-framework` | 3 — Official integrations | Done |
| 16 | [YouTube Data API lookup](16-youtube-data-api.md) | `feature/youtube-api` | 3 — Official integrations | Done |
| 17 | [Cross-link and reciprocal-link analysis](17-crosslink-analysis.md) | `feature/crosslink-analysis` | 3 — Official integrations | Done |
| 18 | [User confirmation of results](18-profile-confirmation.md) | `feature/profile-confirmation` | 4 — Verification | Done |

Branch naming: `feature/<name>` for features, `chore/<name>` for tooling/infra, `fix/<name>` for fixes.
