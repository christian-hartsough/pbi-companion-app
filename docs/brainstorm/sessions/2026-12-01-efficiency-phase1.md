# Session: AI Efficiency Phase 1

**Date:** 2026-12-01 (America/New_York)  
**Scope:** Reliable usage observability (spec §9 Phase 1) — not speculative savings UI.

## Done

- Integration audit (Project store): `internal/efficiency-phase1-audit.md`
- `core/companion/efficiency/`: normalized usage, price catalog, calculate (§6.2 exact), append-only ledger, `EfficiencyService`
- Session instrumentation emits `RUNE_USAGE` (telemetry failures never break chat)
- Shell expose: `efficiency_dashboard`, `session_usage_summary`, `message_usage`, `efficiency_settings`, `record_tool_invocation`
- Workbench: Health → AI Efficiency, chat usage footer, session cost, Settings toggles; listens for `rune:tool-invocation` (PR #20 shape)
- Pricing config: `config/pricing/catalog.example.json` + README instructions
- Decision log row 81 (renumbered on rebase; main already used 72–80)

## Instrumented vs deferred

| Instrumented | Deferred (Phase 2+) |
|---|---|
| Provider usage → normalized buckets | Rune baseline / context-reduction savings KPIs |
| Calculated API cost when rates known | Optimization activity charts, CSV export, trends |
| Local toolbelt events (`local` / unbilled `hybrid`) | Selective retrieval / compaction techniques |
| Chat footer + session cost + Health cost/usage | Invoice reconciliation, budget enforcement |

## Known gaps

- Example catalog only prices `fixture-model`; real models need a data-root `pricing/catalog.json`
- Workbench live streaming of assistant text is minimal; footer attaches on `RUNE_USAGE`
- Independent of Code mockup / toolbelt PRs #17/#18/#20 (consumes hook shape when present)
- No demo seeding of fixture dollars into the real ledger

## Checks

See PR for pytest / validators results.
