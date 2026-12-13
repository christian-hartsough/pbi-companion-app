# PBI Companion

> Working title. Naming is an open question ([D-03](docs/brainstorm/open-questions.md#d-03)).

A Windows desktop companion for Power BI Desktop. An AI agent proposes semantic-model and report changes, Microsoft's Power BI Modeling MCP server executes them, and the app governs every call.

**What this is:** a show-and-tell personal project, built in the open as a demo. Every decision, test and security check is recorded with its reasons, so you can follow how it was built and check the work. It's designed so an enterprise could adopt it later, but that comes second ([decision log row 44](docs/decisions.md)).

*An independent project, not affiliated with or endorsed by Microsoft or Anthropic.*

## Status

| Layer | Where it stands |
|---|---|
| **Core** | Governance, one Claude endpoint, audit JSONL, snapshots, and `Session.undo` — tested offline on Linux ([`core/`](core/README.md)). |
| **Window** | Chat + DAX editor in [`interface/`](interface/README.md); pywebview shell in [`shell/`](shell/README.md). Offline demo and contract tests on Linux. |
| **Desktop product path** | Confirmed on Windows (2026-11-30) against a throwaway Contoso-style model: product shell + live Claude + Microsoft's pinned MCP (`--pbi real`), one approved measure update, undo restore, and drift refuse when Desktop changed underneath. Evidence: [session note](docs/brainstorm/sessions/2026-11-30-windows-desktop-confirmation.md), [catalog](docs/testing/README.md). |
| **Not done** | Polished UI screenshots; delete-impact cards and second-confirm for risky ops; packaged installer; product name ([D-03](docs/brainstorm/open-questions.md#d-03); agent name is Rune). |

This is a working pilot, not a finished product. Claims about Desktop / WebView2 / Microsoft's binary come from Windows evidence in the repo — not from Linux CI alone.

### Screenshots

*Screenshots after UI polish.* Placeholder slots for a later pass (chat with an approval card, DAX editor, and Settings / endpoint):

| Surface | Placeholder |
|---|---|
| Chat + approval card | `docs/media/screenshots/chat-approval.png` *(not yet)* |
| DAX Workshop | `docs/media/screenshots/dax-editor.png` *(not yet)* |
| Endpoint / Settings | `docs/media/screenshots/endpoint.png` *(not yet)* |

## What's worth a look

- **Governance in code, not prompts.** Allowlist, approval, snapshot, audit, and undo sit in Python ([security checks index](docs/testing/README.md#security-and-safety-checks-at-a-glance)).
- **One LLM endpoint, no fallback** ([ADR-0001](docs/adr/0001-single-llm-endpoint-no-fallback.md)).
- **Native window, no listening port** ([ADR-0002](docs/adr/0002-ui-architecture-python-core-webview2.md)).
- **The decision trail.** [WORKBOARD](WORKBOARD.md), [decision log](docs/decisions.md), ADRs, and dated [session notes](docs/brainstorm/sessions/).

## Run it offline

Offline path uses a stand-in Claude and the Contoso fake Power BI backend. No API key, no Desktop, no Microsoft's MCP binary.

**Needs:** Python 3.11+, Node.js (to build the pages).

```text
# From the repo root
pip install -r shell/requirements.txt
cd interface && npm ci && npm run build && cd ..

# Offline demo window (stand-in model + Contoso fake)
PYTHONPATH=core python -m shell --demo
```

Useful checks without a window:

```text
pip install "jsonschema>=4.18"
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
cd core && python -m pytest
cd ../shell && python -m pytest
```

**Live Claude + real Desktop** needs Windows, Power BI Desktop with a throwaway model, a personal key (Credential Manager or `env:`), and a person-accepted Microsoft MCP license. See [`shell/README.md`](shell/README.md). Do not start Microsoft's MCP binary in a cloud Linux session ([decision log row 22](docs/decisions.md)).

## Going public

Tracked files stand alone ([decision log row 45](docs/decisions.md)). Git history on this private repo was already rewritten to drop earlier-work strings.

**Owner choice (not decided here):** flip *this* repo public when ready, or publish a fresh public repo from a clean snapshot. Either works; this landing does not force a migration.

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
| [`docs/media/screenshots/`](docs/media/screenshots/) | Screenshot placeholders for the public landing (files land after UI polish). |
| [`media-src/fun-video/`](media-src/fun-video/README.md) | General-audience Remotion marketing video (T-44). Source only; rendered mp4s are not in git. |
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
