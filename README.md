# PBI Companion

> Working title. Naming is an open question ([D-03](docs/brainstorm/open-questions.md#d-03)).

A Windows desktop companion for Power BI Desktop. An AI agent proposes semantic-model and report changes, Microsoft's Power BI Modeling MCP server executes them, and the app governs every call.

**What this is:** a show-and-tell personal project, built in the open as a demo. Every decision, test and security check is recorded with its reasons, so you can follow how it was built and check the work. It's designed so an enterprise could adopt it later, but that comes second ([decision log row 44](docs/decisions.md)).

**Status:** the first product code is in. The model layer, the window shell and the chat page are chosen and tested ([ADR-0005](docs/adr/0005-model-layer-pydantic-ai.md), [ADR-0006](docs/adr/0006-window-shell-and-chat-page.md)). [`core/`](core/README.md) holds governance and the session; [`interface/`](interface/README.md) holds the chat and DAX pages; [`shell/`](shell/README.md) opens the window and pushes events. Offline demo: `python -m shell --demo` after building `interface/`. Windows WebView2 evidence for the product paths is still separate.

*An independent project, not affiliated with or endorsed by Microsoft or Anthropic.*

## Principles

1. **Claude proposes, the MCP executes, the app governs.** The model never touches Power BI directly. Every tool call passes one guarded choke point: allowlist, approval, snapshot, audit.
2. **One endpoint, plugged in, no fallback.** The app talks to exactly one LLM endpoint, personal or enterprise, that someone deliberately configured. If it is down, AI features pause. Nothing reroutes. ([ADR-0001](docs/adr/0001-single-llm-endpoint-no-fallback.md))
3. **Metadata by default, data by policy.** Only model metadata leaves the device unless an administrator explicitly allows more.
4. **Enforced in code, not in prompts.** Approvals, read-only mode and policy limits are checks in code paths, not instructions to the model.
5. **Useful without AI.** Health checks, the model map, the DAX Workshop, validation and undo run locally and keep working when the endpoint does not.
6. **No server to attack.** The interface runs in a native window with no network port ([ADR-0002](docs/adr/0002-ui-architecture-python-core-webview2.md)), one user per machine, on a laptop or a managed cloud PC ([ADR-0003](docs/adr/0003-deployment-tiers-and-file-storage.md)).

## Repository map

| Path | What lives there |
|---|---|
| [`WORKBOARD.md`](WORKBOARD.md) | **Start here:** prioritized tasks, bugs, potholes (lessons learned) and our working rules. |
| [`docs/decisions.md`](docs/decisions.md) | Every decision so far, and why, in one table. |
| [`docs/plan/delivery-plan.md`](docs/plan/delivery-plan.md) | Build plan for the native desktop app and the future Strict (cloud PC) tier. |
| [`docs/feature-list.md`](docs/feature-list.md) | The feature list: what the app aims to do. |
| [`docs/enterprise/enterprise-readiness-brief.md`](docs/enterprise/enterprise-readiness-brief.md) | The document a security, IT or governance reviewer reads to approve the app. |
| [`docs/architecture/llm-endpoint.md`](docs/architecture/llm-endpoint.md) | Spec for the plug-in endpoint: hosts, auth, preflight, failure behavior. |
| [`docs/architecture/open-webui-vs-native-desktop-app.md`](docs/architecture/open-webui-vs-native-desktop-app.md) | Open WebUI vs. our app: why we chose against building on it, with the differences, pros and cons. |
| [`docs/architecture/model-layer-sdks-vs-pydantic-ai.md`](docs/architecture/model-layer-sdks-vs-pydantic-ai.md) | How the app talks to the model: official SDKs vs. Pydantic AI, and the bake-off that decides it. |
| [`docs/architecture/mcp-tool-surface.md`](docs/architecture/mcp-tool-surface.md) | Microsoft's MCP server as it really is (21 tools, probed on Windows), and the draft classification our guard applies to every operation. |
| [`interface/`](interface/) | **Product UI:** TypeScript chat page (marked + DOMPurify) and Monaco DAX editor, built to classic scripts under `dist/` ([ADR-0006](docs/adr/0006-window-shell-and-chat-page.md)). |
| [`shell/`](shell/) | **App shell:** pywebview entry, `expose()` bridge, Pusher (`run_js`), window-first startup. Offline demo and product-path tests. |
| [`spikes/window-shell/`](spikes/window-shell/) | Window-shell spike (T-04, done): measured evidence for pywebview and the chat choice. Product code lives in `interface/` + `shell/` (T-31). |
| [`spikes/packaging/`](spikes/packaging/) | Packaging check (T-18): both model-layer routes as packaged Windows apps, with size, startup and Defender's verdict. |
| [`core/`](core/) | **Python core:** governance, the endpoint adapter, Microsoft's server policy and launch, the session, and the contract-test rig. Start with [its README](core/README.md). |
| [`spikes/pydantic-ai-limits/`](spikes/pydantic-ai-limits/) | The limit-test spike (T-14, T-15): does Pydantic AI carry our deepest controls? It did, and its code became `core/`. What stays here is the story and the Windows probes of Microsoft's real server, with their saved reports. |
| [`docs/adr/`](docs/adr/) | Architecture decision records, one decision per file. |
| [`docs/brainstorm/open-questions.md`](docs/brainstorm/open-questions.md) | Decision backlog with options, recommendations and status. |
| [`docs/brainstorm/sessions/`](docs/brainstorm/sessions/) | Dated notes from each working session. |
| [`config/`](config/) | JSON Schemas and commented examples for endpoint profiles and endpoint policy. |
| [`tools/validate_config.py`](tools/validate_config.py) | Checks the examples against the schemas and proves bad configs (including fallbacks) are rejected. |
| [`tools/check_links.py`](tools/check_links.py) | Checks that every relative link and anchor in the docs resolves. |
| [`docs/testing/README.md`](docs/testing/README.md) | The test catalog: every test, what it proves, the requirement it covers, latest results, and which Power BI MCP server the tests use. It opens with a [security and safety checks index](docs/testing/README.md#security-and-safety-checks-at-a-glance) for reviewers. |
| [`tools/check_test_catalog.py`](tools/check_test_catalog.py) | Checks that every test is in the catalog, and that the catalog names no deleted tests. |
| [`CLAUDE.md`](CLAUDE.md) | Instructions every agent session loads: workboard, checks, Linux vs Windows split. |
| [`docs/dev/cursor-practices.md`](docs/dev/cursor-practices.md) | How to use Cursor Cloud Agents and Automations on this repo; what CI enforces. |
| [`.github/workflows/checks.yml`](.github/workflows/checks.yml) | CI: repo checks, core, window-shell, and app-shell offline tests on every push and PR. |

## How we work

```text
idea -> open question (D-xx) -> decision (decision log + ADR if big) -> spec -> build
```

- The working rules, priorities and lessons learned are in [WORKBOARD.md](WORKBOARD.md#5-working-rules).
- Status tags used across the docs: **[Planned]** proposed and not built, **[Open]** needs a decision.

## Checks

Locally:

```text
pip install "jsonschema>=4.18"
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
```

The same gates, plus the core and window-shell offline suites, run in GitHub Actions on every push and pull request.

## Next up

See the task list in [WORKBOARD.md](WORKBOARD.md#1-tasks).
