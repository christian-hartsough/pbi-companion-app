# CLAUDE.md

This repo holds the design and build of a governed AI companion for Power BI Desktop. It's a show-and-tell personal project, structured as a public demo; using it at an enterprise may come later, and comes second ([decision log row 44](docs/decisions.md)). The map is in [README.md](README.md). How to run Cursor on this project: [docs/dev/cursor-practices.md](docs/dev/cursor-practices.md).

## Every session

1. Read [WORKBOARD.md](WORKBOARD.md): the task list, the potholes and the working rules. Follow the rules.
2. Skim the newest note in `docs/brainstorm/sessions/`.
3. **One workboard ID per session** (or one tightly coupled pair). Name it in the first commit message and the PR title.
4. Before finishing:
   - Update WORKBOARD.md: statuses, Done, any new potholes.
   - Add a row to `docs/decisions.md` for any decision made, and a session note.
   - Run the checks below (CI also runs them on every PR — T-05).
   - Commit and push to the session branch; open or update the PR.

## Checks

```text
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
python tools/check_css_tokens.py
```

When `core/` changed, also run its tests: `cd core && python -m pytest` (about 80 seconds).

When `shell/` or `interface/` changed, also: `cd shell && python -m pytest`.

When `spikes/window-shell/` changed, also: `cd spikes/window-shell && python -m pytest`.

GitHub Actions runs the same gates on every push and pull request (`.github/workflows/checks.yml`). Prefer fixing CI failures over re-running only locally.

## Platform split

- **This cloud session is Linux.** Docs, `core/`, offline tests, and PRs belong here.
- **Power BI Desktop, WebView2, real Windows Credential Manager, and packaging probes** run on the Windows machine. Prepare scripts and docs here; do not claim those probes passed unless Windows evidence is in the repo.
- Do not start Microsoft's MCP server binary in the cloud (decision log row 22).

## Rules that matter most (the full list is in WORKBOARD.md §5)

- **One LLM endpoint, no fallback** ([ADR-0001](docs/adr/0001-single-llm-endpoint-no-fallback.md)). No code, config, example or test adds a second endpoint or a model substitution.
- **Decisions need a row** in `docs/decisions.md` with a one-line "why".
- **Vet before recommending** (R-14). No recommendation until every major variable is known and vetted; otherwise say what's missing and how to vet it.
- **Name things for what they are.** No letter labels outside a single question.
- **Cite outside claims.** Claims about outside products need a source and a date.
- **Everything committed must be fit to publish** (R-11): no secrets, real customer data, real model content, or an employer's internal details. Examples use Contoso and `.example` domains.
- **Claude now, ChatGPT later** ([ADR-0004](docs/adr/0004-claude-first-chatgpt-later.md)). Core code talks to the model only through our own model interface; only adapters import a provider SDK.
