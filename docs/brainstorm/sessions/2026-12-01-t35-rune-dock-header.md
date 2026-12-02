# Session: T-35 Rune dock header compact row

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35

## What landed

- Left Rune chat dock header is a packed **mascot + icon strip** (`flex-flow: row nowrap`).
- **Permissions**, **Skills**, **Expand**, **Minimize** (and **New chat** when takeover shows it) are `dock-icon-btn` controls with SVG icons, `title`, and `aria-label`.
- No “Ask away” text in the header (kept as mascot `title`) so chrome cannot read as a second label row or a right-packed 2×2.
- `syncExpandControl` no longer overwrites Expand with `textContent` (would wipe the SVG).
- Shell policy test asserts icon buttons, aria-labels, and `flex-flow: row nowrap`.

## Evidence

- v1 (too sparse / read as wrap): `media/workbench-rune-dock-header-v1.png`
- v2 (packed strip): `media/workbench-rune-dock-header-v2.png`

## Out of scope

- Menu contents / skill wiring (still stubs).
- Changing dock width defaults.
