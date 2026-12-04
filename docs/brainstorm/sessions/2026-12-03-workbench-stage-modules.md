# Session: T-41 workbench.ts stage-module split

**Date:** 2026-12-03 (America/New_York)  
**Workboard:** T-41 (structure review §7 item 5; owner greenlight)

## What we did

Split `interface/workbench/src/workbench.ts` (~5.2k lines) into stage modules with **no intentional behavior change**:

| Module | Role |
|---|---|
| `workbench.ts` | Launch, session-file sync, chrome/settings wiring, `window.workbench` API, bootstrap |
| `workbench-runtime.ts` | Shared chrome/session state, stage nav, dock width/takeover, permissions gates, late hooks |
| `workbench-types.ts` / `dom.ts` | Shared types + `$` |
| `model-stage.ts` | Contoso diagram, fields, details, relationship drafts |
| `code-stage.ts` | Formula rail, toolbelt, inspect tabs, History stage UI glue |
| `dock-chat.ts` | Thinking UI, AG-UI bridge, local/demo send path |
| `standards-stage.ts` | Standards library editor (still not wired to policy) |
| `health-efficiency.ts` | Health tab glue + AI Efficiency dashboard |

Existing `history-ledger.ts`, `canvas-stage.ts`, and `model-health.ts` stay as they were.

## Smoke

- `cd interface && npm ci && npm run build` → workbench bundle ~169 KB
- `node interface/workbench/tests/honesty-gates.mjs` → ok
- `node interface/workbench/tests/history-ledger-races.mjs` → 7/7
- `node interface/workbench/tests/canvas-design-spec.mjs` → ok
- Repo gates: `validate_config`, `check_links`, `check_test_catalog`, `check_css_tokens`

## Residual risk

- Shared mutable session/chrome state lives in `workbench-runtime` (`export let` + setters).
- Late hooks (`registerWorkbenchHooks`) break chat ↔ code cycles; call order matters at bootstrap.
- `code-stage` imports prompt constants from `dock-chat` (reserved New Calc list) — keep those lists in sync if chips change.
- No full WebView2 / Desktop smoke in this Linux cloud session.

## Decisions

- Row 89: stage-module split without a new framework; stubs remain stubs.

## Left alone

- Honesty product bugs already fixed in B-13 / #30.
- Core governance, Canvas Phase 1 shape, Model Health scoring, live Desktop inventory.
