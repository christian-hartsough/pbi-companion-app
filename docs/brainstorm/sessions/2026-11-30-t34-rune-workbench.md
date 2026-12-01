# Session: T-34 Rune workbench scaffold

- **Date:** 2026-11-30 (America/New_York)
- **Workboard:** T-34 (agent name slice of T-08 / D-03)

## What landed

- Shared Rune palette tokens in `interface/shared/tokens.css` (ice blue accent `#55CCFF`, cool canvas, navy ink, white panels; Segoe UI; no CDN fonts).
- Hexagon-R mark SVG embedded for CSP / `file://`.
- `interface/workbench/`: persistent **Rune band as chat** (shared log + composer + New chat across stages) + stage host.
- **Stages (v1, row 58):** Code, Canvas, Model, Health, History, Standards. Settings is a dialog, not a stage.
- Code: DAX / calculated column / Power Query M placeholder with result-preview and before/after diff stubs; Copy M.
- Canvas + Standards: thin stubs. Health: MeasureKiller-style hygiene / CSV export stubs. History: full audit + undo-audited stub.
- Stage API on `window.workbench` / `window.runeWorkbench`: `switchStage`, `proposeStage`, `newChat`, `setPose`, `openSettings` — ~200 ms crossfade; respects `prefers-reduced-motion`.
- Shell entry: `python -m shell.workbench --demo`. Existing `python -m shell` (chat page) and `python -m shell.editor` unchanged.

## Out of scope

- Full Rune animation system (static pose attribute only)
- Element-scoped History / type filters
- Live Power Query write-back (copy/paste M is enough for v1)
- Mounting the full AG-UI bridge inside the workbench composition

## Checks

Repo validators + `shell` pytest (workbench CSP / Rune / stage-set assertions).
