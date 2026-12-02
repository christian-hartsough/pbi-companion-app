# Session: T-35 Rune dock header compact row

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35

## What landed

- Left Rune chat dock header is one nowrap row: mascot + **Ask away** + icon toolbar.
- **Permissions**, **Skills**, **Expand**, **Minimize** (and **New chat** when takeover shows it) are `dock-icon-btn` controls with SVG icons, `title`, and `aria-label` — no text labels that wrap.
- Slightly smaller dock mascot (40px) and tighter padding/gap so the chrome stays efficient at default dock width.
- `syncExpandControl` no longer overwrites Expand with `textContent` (would wipe the SVG).
- Shell policy test asserts icon buttons, aria-labels, and `flex-wrap: nowrap`.

## Evidence

Store screenshot: `media/workbench-rune-dock-header-v1.png` (Project store).

## Out of scope

- Menu contents / skill wiring (still stubs).
- Changing dock width defaults.
