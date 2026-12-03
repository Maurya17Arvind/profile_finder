# Task 05 — Brand colour palette

- **Branch:** `feature/theme-palette`
- **Phase:** 1 — Foundation (design)

## Goal
Replace the default blue/indigo accent theme with the supplied brand palette.

## Palette
| Swatch | Hex | Token | Use |
|---|---|---|---|
| Slate blue | `#5C7E8F` | `brand-500` | Primary accent: gradients, badges, highlights, Material key colour |
| Grey | `#A2A2A2` | `ash` | Borders and decoration only (≈2.5:1 on white, too light for text) |
| Mist | `#D4DDE2` | `brand-200` / `mist` / `slate-200` | Soft fills, card borders, dividers |
| White | `#FFFFFF` | — | Surfaces |

Derived shades of `#5C7E8F` (in `frontend/src/tailwind.css`):

| Token | Hex | Token | Hex |
|---|---|---|---|
| `brand-50` | `#f3f6f8` | `brand-600` | `#4d6a79` |
| `brand-100` | `#e8eef1` | `brand-700` | `#3f5764` |
| `brand-200` | `#d4dde2` | `brand-800` | `#33464f` |
| `brand-300` | `#b3c4cd` | `brand-900` | `#26343b` |
| `brand-400` | `#86a1af` | | |

## Accessibility decisions
- White text on `#5C7E8F` is ≈4.3:1, just under WCAG AA (4.5:1) for small text. So:
  - Links and small accent text use `brand-700` (`#3f5764`, ≈7.6:1).
  - Material filled buttons use the M3 primary tone 40 (`#416373`, ≈6.4:1), generated from `#5C7E8F`, so it stays in the same hue.
- `#A2A2A2` is never used for text.

## Changes
- `frontend/src/styles/_theme-colors.scss` — M3 palettes generated with `ng generate @angular/material:theme-color` (primary `#5C7E8F`, neutral `#A2A2A2`).
- `frontend/src/styles.scss` — Material theme uses the generated palettes; page background, text colour, card border and shadow retuned to the palette.
- `frontend/src/tailwind.css` — `brand-*`, `mist` and `ash` tokens; `slate-200` set to mist.
- All `indigo-*` / `blue-*` accent classes replaced with `brand-*` (platform badges keep their own colours).
- `index.html` `theme-color` set to `#5C7E8F`. Transactional e-mail colours updated (`backend/app/services/email.py`).

## Verification
- Production build: no errors or warnings. 11 frontend and all backend tests pass.
- Headless-browser screenshots of the landing and login pages reviewed.
