# Session: B-14 narrow workbench chrome overlap

**Date:** 2026-12-06 (America/New_York)  
**Workboard:** B-14

## What we did

Fixed the class of top-chrome overlaps when the workbench window is narrow (vertical second monitor, ~900–1100px and tighter):

- Contained `.rune-band` / `.band-start` overflow so the connected-file pill cannot paint over stage nav.
- Progressive collapse with Arcane tokens only: hide “Connected” word ≤1240px; icon-only stage buttons + hide Rune identity ≤1140px (`title` / `aria-label` keep every stage reachable).
- Stage nav stays single-row (`nowrap`) with thin scroll fallback instead of wrapping into the pill.
- Sweep: model toolbar hint, code editor head wrap, health tabs / efficiency header wrap, canvas title min-width, history log head wrap. `.dock-head` stays `overflow: visible` so Permissions/Skills menus are not clipped.

## Smoke

- `cd interface && npm ci && npm run build`
- Geometry probe at 1100 / 1000 / 900 / 820: zero overlap area between `#session-connection` and `.stage-nav`
- Repo gates: `validate_config`, `check_links`, `check_test_catalog`, `check_css_tokens`
- `cd shell && python -m pytest` (offline)
- `node interface/workbench/tests/honesty-gates.mjs`

Proof crops (Project store): `media/narrow-chrome-header-1100.png`, `…-1000.png`, `…-900.png`, `…-820.png`, `media/narrow-chrome-band-1000-landscape.png`.

## Left alone (with why)

- Full responsive redesign of every stage panel body — out of scope; only chrome / stage headers that could collide.
- Dock Permissions/Skills menus still overflow the dock width when open (intentional; menus need room). `.dock-head` keeps `overflow: visible` so those absolute menus are not clipped (Bugbot on #33: `overflow-x: auto` would force `overflow-y: auto`).

## Decisions

- Row 90: collapse labels before overlapping; keep centered band.
