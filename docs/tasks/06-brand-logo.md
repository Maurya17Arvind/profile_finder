# Task 06 — Logo, favicon & app icons

- **Branch:** `feature/brand-logo`
- **Phase:** 1 — Foundation (design)

## Concept
A magnifying glass whose lens frames a profile silhouette: *find your own profile*. It is
drawn in the brand palette (Task 05): a `#5C7E8F → #3F5764` gradient tile, a white lens and
handle, and a `#D4DDE2` (mist) profile. It uses simple geometry (64-unit grid) so it stays
legible at 16 px. Deliberately not a face or a camera: the product does no facial recognition.

## Assets (`frontend/public/`)
| File | Size | Use |
|---|---|---|
| `brand/logo-mark.svg` | vector | Master mark; used by the in-app `<app-logo>` |
| `brand/logo.svg` | vector | Mark + wordmark lockup (docs, external use) |
| `favicon.svg` | vector | Modern browsers' tab icon |
| `favicon.ico` | 16 / 32 / 48 | Legacy and Windows tab icon |
| `brand/favicon-32.png` | 32 | PNG fallback |
| `brand/apple-touch-icon.png` | 180 | iOS home screen (full-bleed; iOS applies its own mask) |
| `brand/icon-192.png`, `brand/icon-512.png` | 192 / 512 | Web app manifest |
| `brand/icon-maskable-512.png` | 512 | Android adaptive icon (glyph inside the 80 % safe zone) |
| `site.webmanifest` | — | Name, theme colour `#5C7E8F`, icons |

The PNG and ICO files are rendered from the same geometry as the SVG with Pillow at 8×
supersampling, then downsampled. Regenerate them if the mark changes.

## Wiring
- `src/index.html`: ICO + SVG favicons, apple-touch-icon, manifest link (`theme-color` set in Task 05).
- `shared/components/logo.ts`: uses `brand/logo-mark.svg`; supports `inverse` (on dark backgrounds) and `markOnly`.
- Transactional e-mails show the 192 px PNG mark from `FRONTEND_URL/brand/icon-192.png` (PNG because many mail clients block SVG).

## Verification
- Production build: no errors or warnings; all icons copied into `dist`.
- Dev server serves every asset with the correct content type (`image/svg+xml`, `image/x-icon`, `application/manifest+json`, `image/png`).
- ICO contains 16, 32 and 48 px frames; preview sheet checked at 16, 32, 64, 180, 192 and maskable sizes.
- Screenshots of the landing and 404 pages checked; backend tests and lint pass.
