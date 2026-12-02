# Session: T-35 Code formula toolbelt

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35
- **Decision:** row 71

## What landed

Vertical formula toolbelt left of the Code formula box (ice-cyan, Lucide-named icons as inline SVG — no Lucide npm dependency):

| Tool | Mode | Behavior in this build |
|---|---|---|
| Enforce Standards | Hybrid | Deterministic Contoso score first; AI chat only when not good |
| Comment Code | AI | Distinct prompt with no-invent business-context rule |
| Remove Comments | Local | Strip `//` and block comments; no AI |
| Optimize | Hybrid | Static pattern findings first; AI when none |
| Debug | Hybrid | Syntax/balance validation first; AI when clean |
| Document | AI | Distinct business/technical/usage prompt |
| Compare | Local | Line diff vs opened/applied baseline in Compare dock |
| Save Snippet | Local | `localStorage` (`rune.dax-snippets`); skill metadata optional stub |

Efficiency hooks for Phase 1 worker: `document` event `rune:tool-invocation` plus in-memory log via `window.workbench.getToolInvocationLog` / `recordToolInvocation` (`local` / `hybrid` / `ai`, `billed`, `path`).

## Stack

Branched from `cursor/code-mockup-structure-d208` (#18). Merge after #18 (and #17).

## Out of scope

- Full AI Efficiency ledger / Health UI (separate worker)
- Live provider billing for hybrid/AI paths
- Adding the Lucide npm package

## Windows local launch (owner)

```text
git fetch origin
git checkout cursor/formula-toolbelt-d208
cd interface && npm ci && npm run build && cd ..
PYTHONPATH=core:. python -m shell.workbench --demo
```

Launch session → Code → use the left formula toolbelt.
