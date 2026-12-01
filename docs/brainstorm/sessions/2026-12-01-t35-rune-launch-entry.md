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
- **Code stage:** formula box with copy icon (no Kind / Copy M); right dock tabs **Calculations** (searchable Open/Ref list) and **Compare** (before/after diff); Contoso demo measures/columns; Result preview stub under the editor.

## Out of scope

- Real Power BI Desktop open-project enumeration (Windows).
- Tutorial content.
- Full pose-sheet animation; richer relationship editors beyond the compact strip.

## Checks

Repo validators + `shell` pytest (launch scaffold assertions).
