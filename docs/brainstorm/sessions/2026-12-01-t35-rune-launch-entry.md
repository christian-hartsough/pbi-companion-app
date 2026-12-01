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

## Out of scope

- Real Power BI Desktop open-project enumeration (Windows).
- Tutorial content.
- Full pose sheet / animated mascot beyond the greeting figure.

## Checks

Repo validators + `shell` pytest (launch scaffold assertions).
