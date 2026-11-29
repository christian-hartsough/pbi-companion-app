# 2026-11-29: CI gates and Cursor practices

- **Outcome:** T-05 done for offline gates. GitHub Actions runs the three repo checks, the core suite, and the window-shell suite on every push and PR. How to use Cursor on this repo is documented; a PR automation prompt is versioned for paste into the Cursor UI. Decision log row 47.

## What is hard vs soft

| Hard (Actions) | Soft (instructions + optional Cursor Automation) |
|---|---|
| `validate_config`, `check_links`, `check_test_catalog` | One workboard ID per session |
| `core` offline pytest | Linux vs Windows split; no false Desktop claims |
| Window-shell offline pytest | Session note / decision row hygiene |

## Your clicks

1. Protect `main` and require the three check jobs (see [cursor practices](../../dev/cursor-practices.md)).
2. Paste [`.cursor/automations/pr-checks.md`](../../../.cursor/automations/pr-checks.md) into a Cursor Automation if you want PR comments on top of Actions.

## Left

- **T-05b:** live Claude tests in CI via OIDC (no personal key in the pipeline).
- **T-29:** next product work.
