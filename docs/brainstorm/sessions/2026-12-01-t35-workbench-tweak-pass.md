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

### Follow-ups after Windows review of #22 (done)

5. **Model details height:** bottom details strip gets more vertical room when a table/relationship is selected.
6. **Connected file sync:** launch pick is the one session file — `syncConnectedFile` keeps composer select + Code calc dock on `selectedProjectId` (no silent switch back to Contoso).
7. **Takeover stage chrome:** `enterTakeover` clears stage `aria-current` (`applyNav(null)`); no Standards highlight while full-screen chat owns the view.
8. **Composer chrome:** removed the “Open Model” icon above the input.
9. **Expand vs minimize:** Expand in takeover becomes **Restore left dock** (distinct from Minimize → floating mascot).
10. **Code calcs list:** `DEMO_CALCS_BY_PROJECT` + `activeCodeCalcs()` show the full Contoso (and Throwaway) measure/column catalog for the connected file, not a stub subset.

## Stack

Branched from `cursor/formula-toolbelt-d208` (#20). Merge after #20 (and thus #18 / #17). Draft PR #22.

## Windows PowerShell launch (owner)

```powershell
git fetch origin
git checkout cursor/workbench-tweak-pass-d208
cd interface; npm ci; npm run build; cd ..
python -m pip install -r shell/requirements.txt   # if needed
$env:PYTHONPATH = "core;."
python -m shell.workbench --demo
```
