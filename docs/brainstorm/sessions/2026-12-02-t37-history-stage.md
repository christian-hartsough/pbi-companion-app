# Session: T-37 History stage

- **Date:** 2026-12-02 (America/New_York)
- **Workboard:** T-37
- **Decision:** row 77
- **Base:** stacked after #24 (`cursor/css-token-check-aa86`)
- **Frontend-design / Arcane style guide:** used for History stage chrome (token surfaces only)

## What landed

1. Contoso demo ledger in `interface/workbench/src/history-ledger.ts` (change types, sources, inspector payloads offline).
2. History stage Change Log: search, All/Manual/AI/Local, date-grouped cards, export/filter stubs.
3. Selection inspector tabs: Changes · Impact · Validation · Details (no API).
4. Object versions panel for the selected object (Sales Amount sample timeline).
5. Code inspect History is a compact versions preview that deep-links via `openHistoryStageForChange` (no duplicate audit strip).
6. File-switch reset clears History selection via `resetHistoryStageUi`.
7. Owner confirm (2026-12-02): ship Contoso ledger now; real undo/bridge later; trial Code→History deep-link (row 78).

## Screenshots (Project store)

- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-stage-dark.png`
- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-stage-light.png`
- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-stage-detail.png`
- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-code-deeplink.png` (Code History compact preview)
- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-from-code-deeplink.png` (after Open in History)

## Merge order

After #24. Independent of other stacks once #24 is in.

## Windows PowerShell launch

```powershell
git fetch origin
git checkout cursor/history-stage-aa86
cd interface; npm ci; npm run build; cd ..
$env:PYTHONPATH = "core;."
python -m shell.workbench --demo
```
