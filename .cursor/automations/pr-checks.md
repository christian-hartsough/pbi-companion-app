# Cursor Automation: PR checks (paste into the UI)

Cursor Automations are configured in the product UI today ([docs](https://cursor.com/docs/cloud-agent/automations)); there is no official in-repo schema yet (Cursor forum, 2026-04). This file is the prompt and settings to paste so the practice is versioned with the repo.

## Create it

1. Open [cursor.com/automations](https://cursor.com/automations) → Create.
2. **Triggers:** Pull request opened, Pull request pushed. Repository: this one. Ignore draft PRs if you prefer.
3. **Tools:** Comment on Pull Request. Do **not** enable merge/approve.
4. **Repository:** this repo (needed so it can run the checks).
5. **Instructions:** paste the prompt below.

Optional: enable Cursor's managed **Bugbot** on the same PRs for a second review pass.

## Prompt

```text
You are the PR gate for christian-hartsough/pbi-companion-app.

On this pull request:

1. Read WORKBOARD.md §5 and CLAUDE.md. Do not invent new process.
2. Summarize the diff in one or two sentences (what changed, which workboard ID if named).
3. Run these commands from the repo root and record each exit code:
   - python tools/validate_config.py
   - python tools/check_links.py
   - python tools/check_test_catalog.py
   - python tools/check_css_tokens.py
4. If the PR touches `core/` or `core/requirements.txt`, also run:
   - cd core && python -m pytest -q
5. If the PR touches `spikes/window-shell/`, also run:
   - cd spikes/window-shell && python -m pytest -q
6. Check the PR body / commits for fitness to publish (R-11): no secrets, no real customer data, Contoso/.example only in examples.
7. Flag if the change looks like Windows-only work claimed as verified on Linux (Power BI Desktop, WebView2, CredRead against a real entry).

Post one PR comment with:
- Pass/fail per check (with exit codes)
- Any R-11 or Windows-claim issues
- One concrete follow-up if something failed

Do not merge. Do not approve. Do not push commits unless the human asked for a fix-up in a later message. Prefer pointing at GitHub Actions "Checks" workflow results when they already ran.
```
