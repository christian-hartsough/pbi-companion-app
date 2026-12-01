# Session: T-35 Rune launch entry scaffold

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35

## What landed

- Workbench boot shows a centered Rune-branded **hover splash only if load ≥ 5 seconds** (`DEFAULT_SPLASH_MS`); faster loads skip it.
- After ready: **Rune greeting** with Tutorial stub (“we’ll build this out later”), a list of open Power BI projects, and **Launch session** into the existing workbench chrome.
- Demo mode ships Contoso / Throwaway stand-in open projects; shell exposes `list_open_projects` as the hook for real Desktop discovery later.
- `--force-splash` delays ready past 5s so the splash can be demoed/screenshotted.
- `--auto` still skips the greeting and opens a session so the prior automatic path keeps working.

## Out of scope

- Real Power BI Desktop open-project enumeration (Windows).
- Tutorial content.
- Full mascot animation sheet in-product (SVG mark + face stay CSP / `file://` safe).

## Checks

Repo validators + `shell` pytest (launch scaffold assertions).
