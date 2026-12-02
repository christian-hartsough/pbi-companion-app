# Session: T-35 Arcane Technical Minimalism

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35
- **Decision:** row 74
- **Frontend-design skill:** applied

## What landed

Owner-approved Arcane mock direction applied to the live workbench (stacked after #22):

1. Theme Light/Dark in **Settings** (persisted).
2. Removed the AI actions strip under the formula box.
3. Dock icon order: **Minimize → Expand**.
4. Composer is a **single-line** input + send.
5. Connected file chrome next to the logo: Connected light + word + dropdown.
6. Switching file runs `connectSessionFile` — fresh chat and stage/calc context for the new file.

Shared tokens moved to Arcane dark/light (`interface/shared/tokens.css`). Draft mock under the Project store updated in parallel.

## Stack

Branch `cursor/arcane-minimalism-theme-927b` from `cursor/workbench-tweak-pass-d208` (#22). Merge after #22.

## Windows PowerShell launch

```powershell
git fetch origin
git checkout cursor/arcane-minimalism-theme-927b
cd interface; npm ci; npm run build; cd ..
$env:PYTHONPATH = "core;."
python -m shell.workbench --demo
```
