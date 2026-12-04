# API — Integrations (`/api/v1/integrations`)

| Method | Path | Auth | Success |
|---|---|---|---|
| GET | `/integrations` | – | `200 IntegrationOut[]` |

```json
{ "platform": "instagram", "display_name": "Instagram", "status": "requires_approval",
  "reason": "Instagram has no public profile search API. ...", "lookup_available": false,
  "supports_oauth": true, "supports_public_lookup": false, "link_detection": true,
  "docs_url": "https://developers.facebook.com/docs/instagram-platform" }
```

- `status`: `available | requires_approval | not_configured | degraded | disabled`, the adapter's real state.
- `lookup_available`: true only when the platform's official API can be used right now.
- `link_detection`: links to this platform on the user's own website are recognised (no platform access needed).
- The `website` entry describes the user-website source and is always available.
- `connect_available`: the platform's official sign-in is configured (approved client credentials are set). Only then is a **Connect** button shown. See [oauth.md](oauth.md).
- `connect_reads`: exactly what connecting reads, shown to the user before they connect. `connect_note`: any limitation, e.g. LinkedIn does not share a profile address.
