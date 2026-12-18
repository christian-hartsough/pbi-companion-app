# 2026-12-18: `main` history uses GitHub noreply only

- **Outcome:** Every author and committer on `main` is now `Christian Hartsough <317094642+christian-hartsough@users.noreply.github.com>`. Dates, messages, and trees preserved. Force-pushed `main` with lease. Decision log row 96.
- **Passes:** (1) employer-domain emails on seven commits rewritten away; (2) all remaining identities on `main` (personal gmail, Cursor/Claude/GitHub bot committers, alternate display names) normalized to the same GitHub noreply identity.
- **Tool:** `git filter-repo` (`--mailmap` then `--name-callback` / `--email-callback` on `refs/heads/main`).
- **Verify:** `git log origin/main --format='%an %ae %cn %ce' | sort -u` is a single line — that noreply identity only.
- **Follow-on:** Open PR #37 and any other pre-rewrite remote branches still carry old SHAs until rebased or retired. Rebase again after this tip. Do not merge #37 as-is. Do not put employer or personal mailboxes back into tracked files or commit metadata (R-11).

## Counts

| Item | Value |
|---|---|
| Commits on `main` rewritten (full identity normalize) | 137 |
| Previous tip (after employer scrub only) | `4b1c6a9398c0e67457159faa7328c4935b85c541` |
| Current tip of `main` | `944509f04c2a648e8c714825e1f38e2e40d71e37` |
| Force-push | Succeeded (`--force-with-lease`) |

## Checks

Docs-only change on this branch; ran:

```text
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
python tools/check_css_tokens.py
```
