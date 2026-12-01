# Session: T-34 Rune workbench scaffold

- **Date:** 2026-11-30 (America/New_York)
- **Workboard:** T-34 (agent name slice of T-08 / D-03)

## What landed

- Shared Rune palette tokens + hexagon-R mark (`interface/shared/`).
- `interface/workbench/`: Rune band **always in front** (z-index) atop stages.
- **Rune band is chat** — shared log + composer across stages; **New chat** clears the log.
- **Rune takeover:** full-screen chat/brainstorm overlay over stages (`Talk to Rune` / Escape / Back to stage). Not a menu item.
- **Stages (workflow order, row 59):** Standards → Model → Code → History → Canvas → Health.
- Code: DAX / column / M with preview + before/after stubs; Copy M.
- Health: MeasureKiller-style hygiene / CSV stubs. History: full audit + undo-audited stub.
- Settings dialog (not a stage).
- API: `switchStage`, `proposeStage`, `enterTakeover`, `exitTakeover`, `newChat`, `setPose`, `openSettings`.
- Shell: `python -m shell.workbench --demo`. Standalone chat/editor unchanged.

## Out of scope

- Full Rune animation; element-scoped History; live PQ write-back; full AG-UI in the band.

## Checks

Repo validators + `shell` pytest (CSP / workflow order / takeover assertions).
