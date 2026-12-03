# Session: T-39 Canvas Phase 1

- **Date:** 2026-12-02 (America/New_York)
- **Workboard:** T-39
- **Decision:** row 82
- **Base:** `main` (independent of closed stack)
- **Frontend-design / Arcane style guide:** auto-applied (`--rune-*` tokens; Christian notified)

## Intended product workflow (owner)

1. Establish intent → 2 Collaborate → 3 Visualize → 4 Iterate → 5 Approve → 6 Build → 7 Verify.

Phase 1 = steps 1–5 (through lock/approve + blueprint). Steps 6–7 deferred — no report/model writes.

Center tabs map: **Blockout** (collaborate) · **Mockup** (visualize/iterate) · **Blueprint** (approve).

## Toolbar by phase (owner follow-up)

| Tab | Actions |
|---|---|
| Blockout | Undo, Redo, Fit, Prompt |
| Mockup | Generate/Regenerate, Fit, Prompt, version strip |
| Blueprint | Lock & approve, Export, Fit |

Shared chrome (design name, saved/dirty) always visible. Inapplicable actions are hidden; disabled controls keep an explicit title reason (no silent no-ops).

## What landed

1. Replaced Canvas stub with center workspace + right design dock; left Rune chat unchanged.
2. Validated design spec (`schema_version` 1) + durable store `{data_root}/canvas/{file_key}/design.json` (+ `versions.json`, `assets/`). Shell: `canvas_load` / `canvas_save`.
3. Manual blockout: add/move/resize/label/delete/lock, grid/snap, undo/redo, local wireframe PNG.
4. Deterministic prompt compiler + Blueprint markdown; Generate/Regenerate gated by `image_generation_capabilities` (unavailable → clear provider UX, no fake agent).
5. Dirty/stale/pending/failed/approved states; version strip; export PNG/spec/blueprint; local crop + attach-to-chat metadata.
6. Contoso seed UI-only when store empty; mockups labeled “Concept mockup · illustrative data”.
7. Tests: core validation/locks/prompt/stale/store; shell round-trip + Node design-spec; workbench policy asserts.

## Screenshots (Project store)

- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/canvas-phase1-dark.png`
- `/cursor/stores/bc-9d3c2b61-cf0f-4e46-b35b-69ec0a431aa8/media/canvas-phase1-light.png`

## Merge order

Independent of the closed stack — can merge in any order vs other open PRs after CI green.

## Windows PowerShell launch

```powershell
git fetch origin
git checkout cursor/canvas-phase1-d57b
cd interface; npm ci; npm run build; cd ..
$env:PYTHONPATH = "core;."
python -m shell.workbench --demo
```
