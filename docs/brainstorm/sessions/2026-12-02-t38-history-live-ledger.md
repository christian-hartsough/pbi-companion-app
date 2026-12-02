# Session: T-38 History live ledger

- **Date:** 2026-12-02 (America/New_York)
- **Workboard:** T-38
- **Decision:** row 79
- **Base:** stacked after #25 (`cursor/history-stage-aa86`)
- **Frontend-design / Arcane style guide:** History chrome unchanged; live events reuse existing cards

## What landed

1. **Live recording** from Apply (measure/column), relationship Apply, formula toolbelt (comments / standards / documentation), Standards editor commit, and `undoViaBridge` (Restoration) when the shell expose is present. Sources: Manual · AI · Local · External · Restoration.
2. **Durable store** `HistoryStore` under the existing app data root:
   - Path: `{data_root}/history/{file_key}/ledger.json`
   - `file_key` = connected project / workspace id (sanitized)
   - Cap: **200** changes per file (`MAX_HISTORY_PER_FILE`); oldest dropped on save
   - Contoso seed is **UI-only** when the store is empty — never written as the durable ledger
3. Shell expose: `history_load` / `history_save` on the chat/workbench page functions (same data root as audit/snapshots).
4. Browser without pywebview mirrors to `localStorage` (`rune.history.v1.<fileKey>`) for offline demos only; real reopen durability is the data-root file.

## Limits (documented)

| Limit | Value |
|---|---|
| Per-file change cap | 200 |
| Schema version | 1 (`HISTORY_SCHEMA_VERSION`) |
| Seed persistence | None — seed only when load returns empty |
| Path escape | `sanitize_file_key` rejects `..` / separators |

## Follow-up (Bugbot highs)

1. `loadGeneration` token — stale `loadHistoryForFile` results are discarded after a newer file switch.
2. Debounced persist captures `{key, changes}`; `loadHistoryForFile` flushes/cancels pending writes so they cannot land on the wrong `activeFileKey`.
3. On load start, clear `liveChanges` when flipping `activeFileKey`; on load finish (success or stale), cancel mid-await pending snapshots so old rows cannot be written under the new key.
4. Mid-load uses empty/`loadingHistory` state — Contoso seed is not shown while a durable load is in flight.
5. Mid-load `recordHistoryChange` keeps `loadingHistory` set; `schedulePersist` / flush / explicit persist no-op until load finishes so a 120ms debounce cannot clobber disk then diverge from memory.
6. Stale `loadHistoryForFile` completions do not call `cancelPendingPersist` — a newer load may already own a live debounced `history_save`.
7. `launchSession` calls `loadHistoryForConnectedFile` so History binds to the launched project (not only `connectSessionFile`).
8. Race coverage: `interface/workbench/tests/history-ledger-races.mjs` via `test_history_ledger_stale_load_and_persist_key_races`.

## Screenshots (Project store)

- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-live-dark.png`
- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/history-live-light.png`

## Merge order

After #25. Restack onto #25's head if it moves.

## Windows PowerShell launch

```powershell
git fetch origin
git checkout cursor/history-live-ledger-cdf8
cd interface; npm ci; npm run build; cd ..
$env:PYTHONPATH = "core;."
python -m shell.workbench --demo
```
