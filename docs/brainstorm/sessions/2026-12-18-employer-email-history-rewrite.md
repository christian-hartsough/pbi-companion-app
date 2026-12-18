# 2026-12-18: Employer-domain emails removed from `main` history

- **Outcome:** Seven commits on `main` had author and committer emails on an employer domain. Owner confirmed they were personal work. Rewrote **email only** to `christian.hartsough@gmail.com` (already present on other commits). Force-pushed `main` with lease. Decision log row 96.
- **Tool:** `git filter-repo --mailmap` with an email-only mapping (names, dates, messages, trees preserved).
- **Verify:** `git log --all --format='%ae %ce' | sort -u` on the rewritten local refs / on `origin/main` shows no employer-domain addresses.
- **Follow-on:** Open PR #37 (`cursor/rune-pitch-video-708c`) and any other pre-rewrite remote branches still carry the old SHAs until rebased or retired. Do not merge #37 onto the old base. Do not put the employer address back into tracked files (R-11).

## Counts

| Item | Value |
|---|---|
| Commits whose author/committer email changed | 7 |
| Old tip of `main` | `3b8d0f37aa8ee5c4535c97af3e24dfbe5acb82a6` |
| New tip of `main` | `4b1c6a9398c0e67457159faa7328c4935b85c541` |
| Force-push | Succeeded (`--force-with-lease`) |

## Checks

Docs-only change on this branch; ran:

```text
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
python tools/check_css_tokens.py
```
