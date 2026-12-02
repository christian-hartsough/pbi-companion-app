# Session: T-35 workbench tweak pass

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35
- **Decision:** row 72

## What landed

Owner Windows review fixes on the formula-toolbelt tip:

1. **Chat:** removed dock-header Rune chrome mascot; message avatars remain. Thinking row rotates progress messages with a spinner; 18s timeout recovers.
2. **Logo:** splash + band use `rune-logo-r-polished.png` (hexagonal R). Floating/full mascot sheet unchanged.
3. **Model:** `user-select: none` while panning; field-list wheel scrolls the list; minimap is a bottom-right corner overlay; nodes use top-left origin so expand does not jump; only the chevron expands fields; table click highlights + relationships + bottom details strip.
4. **Stuck thinking:** demo / no `chatBridge` path completes locally (presets like Review data model / Analyze the model). Live bridge still uses `api.send` with timeout fallback.

## Stack

Branched from `cursor/formula-toolbelt-d208` (#20). Merge after #20 (and thus #18 / #17).

## Windows PowerShell launch (owner)

```powershell
git fetch origin
git checkout cursor/workbench-tweak-pass-d208
cd interface; npm ci; npm run build; cd ..
python -m pip install -r shell/requirements.txt   # if needed
$env:PYTHONPATH = "core;."
python -m shell.workbench --demo
```
