# Session: B-14 header overlap robust (round two)

**Date:** 2026-12-13 (America/New_York)  
**Workboard:** B-14  
**Design:** followed the frontend-design skill; kept Arcane `--rune-*` tokens only (no new palette).

## Root cause

PR #33 collapsed chrome with **viewport** `@media (max-width: 1240/1140)`. That fixed true CSS viewports under those cliffs, but:

1. Just above the cliffs (e.g. ~1141–1300, long file names) the left `1fr` track filled and the pill sat in the **column-gap** beside Standards (gap ≈ 10px) while stage **labels still showed**.
2. Native `<select>` dropdown chrome can paint past `overflow: hidden`, so the caret looked stacked on Standards even when layout boxes barely cleared.
3. Windows WebView2 + display scaling + Segoe UI metrics mean a window that “looks ~990px” can disagree with the viewport the media queries see; collapsing from **band container width / measured fit** is the durable rule.

## What we did

- `.rune-band`: `container-type: inline-size`; baseline `@container` collapse (same visual steps as before).
- `band-chrome.ts`: ResizeObserver + progressive classes `band-hide-word` → `band-compact` → `band-tight` until pill↔nav gap ≥16px and the select is not truncated while Connected/identity remain.
- Connection pill: `session-file-shell` + `appearance: none` select with ellipsis + SVG caret **inside** the pill (not over siblings).
- Left `.dock-head` alone (no `overflow-x: auto`).
- Diff limited to chrome CSS/HTML/TS (+ tests/docs/CI); did not touch `shell/workbench.py` or file-list logic (concurrent workers).

## Smoke

- `cd interface && npm ci && npm run build`
- `node interface/workbench/tests/band-chrome-density.mjs`
- `node interface/workbench/tests/honesty-gates.mjs`
- `cd shell && python -m pytest tests/test_band_chrome_density.py tests/test_header_chrome_overlap.py`
- Repo gates: `validate_config`, `check_links`, `check_test_catalog`, `check_css_tokens`
- Playwright geometry matrix (900–1300, DPR 1 / 1.25 / 1.5, long/short names, light/dark): zero overlap, gap ≥16

Proof (Project store): `media/b14r2-header-990-dpr125-dark.png`, `…-990-dpr125-long.png`, `…-1241-dpr125-dark.png`, `…-1300-dpr1-long.png`, `media/b14r2-narrow-chrome-band-990-landscape.png`, `…-1241-landscape.png`.

## Decisions

- Row 93: measured-fit density + in-pill caret; container queries as baseline (row 91 is T-42; row 92 is B-15 mascot).

## Merge order / Windows check

See the PR body. Concurrent branches may touch `shell/workbench.py` / file list / mascot — merge those first or after; this PR should be chrome-only and rebase cleanly on `interface/workbench` chrome files.
