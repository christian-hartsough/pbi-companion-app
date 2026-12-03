# Session: honesty bugfix pass (B-13)

**Date:** 2026-12-03 (America/New_York)  
**Workboard:** B-13 (structure review §5 / §7 items 1–4)

## What we did

Fixed four confirmed demo honesty bugs so Christian’s hands-on pass matches the toggles and labels:

1. **Read only / Auto approve** — Apply, relationship apply, mutating toolbelt actions, and standards history writes refuse when Read only is on; Apply / relationship Apply buttons disable; Read only and Auto approve mutually exclude. Full data access → Current Result unchanged.
2. **Code inspect History** — `openCodeCalc` / New Calc / empty-catalog refresh set `codeHistObjectKey = historyObjectKeyForOpenCalc()`; inspect lead uses `openCalcTitle()` instead of hardcoding Sales Amount.
3. **Model file alignment** — Contoso-only banner when Throwaway Model is connected (smallest honest fix; no fake Throwaway diagram or live Desktop claim).
4. **Canvas Export PNG** — when no mockup image exists, status shows “No mockup yet — exporting wireframe” before the wireframe download.

Helpers live in `interface/workbench/src/rune-permissions.ts` with a cheap Node/shell test (`test_honesty_gates.py`).

## Decisions

- Row 87: demo permission honesty + Contoso banner + PNG status (page toggles still not Session governance).

## Left alone (out of scope)

- Full `workbench.ts` split; live MCP / Desktop inventory; Standards/Skills wiring; PDF/CSV Report Center; Model Health scoring rewrite; bridging permissions into core.

## Checks

Repo gates + shell honesty Node test; interface rebuild for workbench bundle.
