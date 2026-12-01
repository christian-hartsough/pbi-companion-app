# Session: T-35 Rune launch entry scaffold

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35

## What landed

- Workbench boot shows a centered Rune-branded **hover splash only if load ≥ 5 seconds** (`DEFAULT_SPLASH_MS`); faster loads skip it.
- Splash chrome: hex mark + loading bar only (no name text), with light ice-blue ring/spark motion.
- After ready: **Rune greeting** with whole-mascot front figure (`rune-mascot-greet.png`), Tutorial stub, open Power BI projects, and **Launch session**.
- **Launch session** opens full-size Rune takeover chat (not Standards-first) with persona opener from [`docs/rune-persona.md`](../../rune-persona.md).
- Demo mode ships Contoso / Throwaway stand-in open projects; shell exposes `list_open_projects` as the hook for real Desktop discovery later.
- `--force-splash` delays ready past 5s so the splash can be demoed/screenshotted.
- `--auto` still skips the greeting and opens a session so the prior automatic path keeps working.
- **Model stage (owner polish):** searchable Tables dock (still collapsible); layout dropdown star/LTR/TTB; table click highlights node + connected edges; relationship line click shows a bottom details strip (from/to, cardinality, active, cross-filter).
- Mascot crops refreshed from [`docs/media/rune-mascot-sheet.jpg`](../../media/rune-mascot-sheet.jpg); accent tokens nudged to sheet ice-cyan (`#33e6ff` / `#00c8e6`).
- Left dock header drops the redundant “Rune” label (app title stays top-left); mascot + Ask away + Expand remain.
- **Code stage:** selected-calc full name as editor title; New Calc / Apply (New Calc prompts via Rune chat); copy / undo / redo + Standards chip; Calculations/Compare dock; Previous|Current results.
- **Rune → formula box (demo):** public `window.workbench` APIs `getCodeDraft`, `setCodeDraft`, `selectCodeRange`, `highlightCodeText`, `applyCodeCalc`. Offline/demo chat intercepts “rewrite to SUMX”, “highlight the SUM”, “apply”, and `set formula to …` before `api.send`. `setCodeDraft` records undo history like typed edits. Evidence: store media `workbench-code-stage-v7.png`.
- **Rune dock chrome:** Permissions + Skills menus; Minimize → floating left-edge Rune at 50% opacity (click restores); Full data access defaults off and gates Current Result (no fake live data). Dock + minimized float use the facing-user mascot crop. Evidence: `workbench-rune-permissions-v2.png`, `workbench-rune-minimized-v3.png`.
- **Expand takeover:** big centered full-body Rune (`rune-mascot-full.png`) + starter prompts (App tour / Workshop a calc / Review data model / Health Check) that send that prompt. Chat dock uses one sleek gradient with no hairline splits between header / thread / composer. Evidence: `workbench-rune-expand-v2.png`.
- **Code side dock:** collapses to a thin right bar with double-chevron restore. Evidence: `workbench-code-dock-collapsed-v1.png`.
- **Model camera + fields:** wheel zoom, double-click focus / zoom-out, Fit, RTS mini-map; table nodes expand field lists (8 visible + scroll); field→field drag opens Propose with stub Rune eval + Apply/Cancel. Evidence: `workbench-model-zoom-v1.png`.
- **Bugbot follow-ups on `ac8cfa8`:** Expand keeps an existing thread visible; chat “apply” is exact-intent only (no double bubble); New Calc chat binds kind/name/table; relationship Apply event carries the draft; exit Expand refits the Model canvas.

## Out of scope

- Real Power BI Desktop open-project enumeration (Windows).
- Tutorial content.
- Full pose-sheet animation; committing drag-built relationships into the live model.

## Checks

Repo validators + `shell` pytest (launch scaffold assertions).
