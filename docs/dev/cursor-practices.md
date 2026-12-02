# Using Cursor on this project

How we run agents so the workboard rules stay honest. Product docs: [Cloud Agents](https://cursor.com/docs/cloud-agent), [Automations](https://cursor.com/docs/cloud-agent/automations).

## What is enforced where

| Practice | Enforced by | Soft vs hard |
|---|---|---|
| Repo checks and offline tests on every PR/push | GitHub Actions [`.github/workflows/checks.yml`](../../.github/workflows/checks.yml) (T-05; includes CSS token gate T-36) | **Hard** — merge is blocked once branch protection requires the checks |
| Agent reads workboard, one task, updates board/decisions/session note | [`CLAUDE.md`](../../CLAUDE.md) (and this page) | Soft — agents are instructed; you still review the PR |
| No Windows Desktop claims from a Linux cloud session | `CLAUDE.md` + PR automation prompt | Soft — called out in review comments |
| Extra PR commentary / Bugbot | Cursor Automation (paste [`.cursor/automations/pr-checks.md`](../../.cursor/automations/pr-checks.md)) | Soft — UI-configured; prompt is versioned here |

Cursor Automations are **not** config-as-code in the product yet (Cursor still exploring that; forum 2026-04). The markdown under `.cursor/automations/` is the source you paste into the UI so it can be reviewed in git.

## Recommended workflow

1. **Cloud Agent** for one workboard ID at a time (T-29, T-30, …). Start from [cursor.com/agents](https://cursor.com/agents) or Desktop → Cloud.
2. Agent opens a PR; **Checks** workflow must pass.
3. You review; optional Cursor automation comments; merge.
4. **Windows machine** only for Desktop / WebView2 / real Credential Manager evidence — paste results back for the agent to file.

## Turn on branch protection (your click)

In GitHub → Settings → Branches → protect `main`:

- Require a pull request before merging.
- Require status checks: `Config, links, catalog`, `Core offline suite`, `Window-shell offline suite`.

Until that is on, Actions still run and report, but merges are not blocked.

## Turn on the Cursor Automation (your click)

Follow [`.cursor/automations/pr-checks.md`](../../.cursor/automations/pr-checks.md). Optional: enable managed Bugbot on the same PRs.

## What we deliberately do not automate

- Nightly “keep building the product” agents (needs your judgment on decisions / R-14).
- Live Claude API tests in CI (needs a key; later: OIDC — T-05 second half).
- Power BI Desktop or WebView2 probes (wrong OS in the cloud).
