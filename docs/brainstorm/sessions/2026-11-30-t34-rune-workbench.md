# Session: T-34 Rune workbench scaffold

- **Date:** 2026-11-30 (America/New_York)
- **Workboard:** T-34 (agent name slice of T-08 / D-03)

## What landed

- Shared Rune palette tokens in `interface/shared/tokens.css` (ice blue accent `#55CCFF`, cool canvas, navy ink, white panels; Segoe UI; no CDN fonts).
- Hexagon-R mark SVG embedded for CSP / `file://`.
- New `interface/workbench/` page: persistent Rune band (name, status, static expression slot) + stage host for Chat / Model / Health / History; Settings as a dialog stub.
- Stage API on `window.workbench` / `window.runeWorkbench`: `switchStage`, `proposeStage`, `setPose`, `openSettings` — ~200 ms crossfade; respects `prefers-reduced-motion`.
- Chat and Model are real-ish placeholders; Health and History are thin stubs.
- Shell entry: `python -m shell.workbench --demo`. Existing `python -m shell` (chat) and `python -m shell.editor` unchanged.
- Chat/editor pages link the shared tokens; build copies tokens next to each dist folder.

## Out of scope (as planned)

- Full Rune animation system (static pose attribute only)
- History UI completeness / AG-UI bridge on the workbench composition
- Public screenshot polish

## Checks

Repo validators + `shell` pytest (includes workbench CSP / Rune naming assertions).
