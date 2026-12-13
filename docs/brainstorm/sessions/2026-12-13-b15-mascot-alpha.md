# Session: B-15 mascot alpha holes

**Date:** 2026-12-13 (America/New_York)  
**Workboard:** B-15

## What we did

Fixed transparent holes inside the Rune mascot silhouette on the Expand / chat empty state (“What should we transmute in …?”) and the other UI poses:

- **Assets used by UI:** takeover empty state → `interface/shared/rune-mascot-full.png`; launch greeting → `rune-mascot-greet.png`; dock avatar / minimized float → `rune-mascot-dock.png` (copied into `interface/dist/workbench/` by `interface/build.mjs`). Logo `rune-logo-r-polished.png` was already fully opaque — left alone.
- **Root cause:** cutout/background removal keyed light robe fills. On `full`, hole pixels kept white RGB with alpha 0. On `dock`/`greet`, many hole pixels were alpha 0 with black RGB, so alpha-only repair would have painted black blotches.
- **Fix:** flood-fill fully transparent pixels from the image border → exterior. Keep exterior transparent; keep semi-transparent fringe that touches the exterior (AA); set the rest of the silhouette to alpha 255. For `full`, that restored the white robe. For `dock`/`greet`, regenerated head crops from the fixed `full` (same 118×100 and 194×165 boxes) because pose-preserving inpaint looked mottled. No CSS backing plate.
- Consulted the frontend-design skill; change is asset-only (Arcane light/dark safe via real opacity, not a theme hack).

## Smoke

- `cd interface && npm ci && npm run build`
- Alpha probe: deep-interior alpha 255; no interior alpha-0 holes on all three PNGs
- Repo gates: `validate_config`, `check_links`, `check_test_catalog`, `check_css_tokens`
- `cd shell && python -m pytest` (offline)

Proof (Project store): `media/b15-mascot-alpha-before-after-landscape.png`, `media/b15-mascot-poses-fixed-dark.png`.

## Left alone (with why)

- Re-cutting every sheet pose beyond the three UI PNGs — only these are referenced by workbench HTML / dock-chat.
- Automated CI alpha assertion — optional follow-up; PH-22 / R-18 document the manual check for now.

## Decisions

- Row 92: opaque silhouette via asset repair; dock/greet from fixed full (row 91 is T-42 on main).
