# Session: T-40 Model Health dashboard

**Date:** 2026-12-02 (America/New_York)  
**Scope:** Contoso-demo Model Health instrument panel on Health stage (spec Rev 2).

## Done

- Core `companion/health/`: `AuditSnapshot` contracts, score/coverage helpers, Contoso fixture (70/80/90/95/85 → 82.5 → display 83), recommendations, Markdown/JSON exports, `ModelHealthService`
- Session + shell expose: `model_health_dashboard`, `model_health_export` (local only; never an AI request)
- Workbench: Hygiene stub → **Model Health** tab (default Health landing); AI Efficiency sibling preserved
- UI: headline score + callouts, five categories with Ask Rune → chat dock, recommended actions, compact history, Report Center, freshness line, methodology panel
- Design: Arcane `--rune-*` tokens + frontend-design skill (instrument panel, not a second IDE); matches Efficiency KPI / History glanceable patterns
- Offline Contoso seed when the pywebview bridge is absent (History-style)

## Visual pass (2026-12-03)

Aligned Health panel to `media/health-instrument-panel-ref.jpg` inside existing workbench chrome:
- Circular score gauge; category card row; Health Trend; Findings panel
- Removed fixed Recommended Actions + later removed bottom-right plan card → Trend/Findings expand
- **Generate maintenance plan** is a Health-only **Suggestions for you** chip (click to send; no AI on Health entry)
- Export Report restyled to pill (download icon + label + divider + chevron) per `media/health-export-report-btn-ref.jpg`
- **DAX Safety** shown as diagnostic-only sixth card; five-category weighted score unchanged
- Model size stays **Not available** under metadata-only Contoso (no fake MB)
- No third-column Action Dock (uses left Rune chat)

## Findings panel (2026-12-03 follow-up)

Replaced split **Who acts** lists with **Findings, sorted by who acts** (exactly two segments):
- **Rune can fix N** — safe-batch rows with count / title+rule / reason / examples / **Include in pass** (local selection only)
- **Needs your review M** — denser Contoso rows with per-row CTAs (**Draft descriptions**, **Propose parameters**, **Show rewrite**, **Plan renames**) that focus chat; no auto AI
- Helper line under the toggle explains the active bucket
- Health Trend stays beside Findings; screenshots refreshed under Project store `media/`

## Report Center (2026-12-03 follow-up)

Filled empty space under Health Trend with **Report Center** (decision log row 86):
- Category-scoped Markdown downloads mirroring top chips (Bloat, Definitions, Maintenance, Naming, Folders, DAX Safety diagnostic)
- Distinct from top-right **Export Report** (whole-model overview only)
- Honest partial: Markdown wired; PDF/CSV labeled not yet available — no fake download success
- Spec updated in Project store `docs/rune-model-health-spec.md` §9

## Landscape fit (2026-12-03)

Density pass so Model Health fits a landscape workbench viewport (~1440×900) without scrolling or clipped category cards: tighter spacing, smaller gauge/trend, keep 6-up category row until ≤900px stage width (docked layout used to wrap early at 1100px).

## Bugbot mediums on tip `bedd562` (2026-12-03)

- Health **Generate maintenance plan** chip: show only when `current === "health"` **and** Model Health tab (hide on boot/Standards and on AI Efficiency).
- Offline Export Report fallback: Markdown/JSON content matches the selected overview type (`executive` / `full` / `action_plan` / `history`) instead of always writing the executive stub / whole dashboard JSON.

## Deferred (Phase 1 follow-up)

| Deferred | Notes |
|---|---|
| Live capability-aware audit orchestration | Demo-fed `AuditSnapshot` contract is ready |
| Automatic refresh after committed changes | Spec §2 steps 6–7 |
| PDF / CSV report formats | Markdown + JSON wired now |
| Scheduling / email | Out of scope per spec |
| Folding AI cost into health score | Explicitly never |
| Folding DAX Safety into weighted score | Diagnostic-only until policy decision |

## Checks

See PR for validators / pytest / interface build results.
