# The core

The Python core of the app ([ADR-0002](../docs/adr/0002-ui-architecture-python-core-webview2.md)): everything that matters for safety. The window only displays what the core pushes to it, and it can answer an approval card only through the core.

**Status (2026-11-29): the first slice.** The model layer, the governance checkpoint, Microsoft's server policy and launch, and the session the window talks to are built and tested offline. It isn't a runnable app yet: no window is wired to it, and the endpoint profile, the API key, the audit log and the undo store aren't built. [What's missing](#whats-not-here-yet) lists them.

## How a message flows

```mermaid
flowchart LR
    W["Window<br>(web page)"] -- "send, respond" --> S["Session<br>session.py"]
    S -- "numbered events,<br>pushed" --> W
    S --> A["Agent<br>agent.py"]
    A -- "one endpoint,<br>no fallback" --> E["Endpoint adapter<br>endpoint.py"]
    E --> C["Claude"]
    A --> G["Checkpoint<br>governance/"]
    G -- "allowed, approved calls" --> M["Microsoft's MCP server<br>powerbi/server.py"]
    M --> P["Power BI Desktop"]
```

Every tool call the model makes passes the checkpoint. It decides whether the model may see the tool at all, whether the call is allowed, and whether a person must approve it first. Only then does the call reach Microsoft's server.

## What's in it

| Path | What it is |
|---|---|
| [`companion/endpoint.py`](companion/endpoint.py) | The endpoint adapter: one profile becomes one Claude client. The **only** file that imports a provider SDK. Caches the tool list and the instructions on every request. |
| [`companion/agent.py`](companion/agent.py) | Wires the model, the governed toolset and the run-level hooks into one agent. The app and the tests both build it here. |
| [`companion/governance/`](companion/governance/) | The checkpoint: deny-by-default tool visibility, argument guards, mode re-checked when a call runs, the approval ledger, a fail-closed snapshot, a timeout and paired audit events. Imports nothing provider-specific. |
| [`companion/powerbi/policy.py`](companion/powerbi/policy.py) | What each of Microsoft's 233 operations is: a read, data, a write, or blocked. Anything unlisted is refused. |
| [`companion/powerbi/server.py`](companion/powerbi/server.py) | Starts Microsoft's server: the pinned binary, documented flags only, no secrets in its environment, and only after a person has accepted its license. |
| [`companion/session.py`](companion/session.py) | The window's conversation with the core: `send` and `respond` in, numbered AG-UI events out. |
| [`rig/`](rig/) | The contract-test rig: a fake Claude server and a fake Power BI server that misbehave on purpose. Not shipped. |
| [`tests/`](tests/) | 77 tests, each listed in the [test catalog](../docs/testing/README.md#catalog-the-cores-tests) with what it proves. |

The package is called `companion` after the working title. Naming is an open question ([D-03](../docs/brainstorm/open-questions.md#d-03)), and a rename is mechanical.

## The rules the code enforces

Each has a test, and the [security checks index](../docs/testing/README.md#security-and-safety-checks-at-a-glance) says what each one guards against.

- **One endpoint, no fallback** ([ADR-0001](../docs/adr/0001-single-llm-endpoint-no-fallback.md)). One client, one model. A refusal or an outage is reported, never rerouted. A static test bans every fallback feature.
- **Only the endpoint adapter imports a provider SDK** ([ADR-0004](../docs/adr/0004-claude-first-chatgpt-later.md), [ADR-0005](../docs/adr/0005-model-layer-pydantic-ai.md)). A static test enforces it, so the ChatGPT version later is a new adapter and nothing else.
- **A write runs only after a person approves exactly that change, once.** The approval is recorded in our own ledger, tied to the exact arguments. Pydantic AI's own "approved" flag is never trusted alone.
- **The window can't approve by itself.** It must name the change that is waiting and carry the fingerprint the card showed. Anything else is refused ([decision log row 36](../docs/decisions.md)).
- **Microsoft's server runs pinned and quiet** ([row 29](../docs/decisions.md)): one exact version, documented flags only, a scrubbed environment, and a license a person accepted.
- **The tool list is cached on every request** ([row 30](../docs/decisions.md)), since Microsoft's tool definitions are about 32,000 tokens.

## Run the tests

From this folder, on Linux or Windows. Python 3.13 is the version the suite is pinned and tested on:

```text
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                       # offline, about 80 seconds, no key or network needed

# The live tier, against the real Claude API (a few cents; needs an account with API credit):
RUN_LIVE=1 ANTHROPIC_API_KEY=... .venv/bin/python -m pytest -m live
```

Versions are exact in [`requirements.txt`](requirements.txt). An upgrade is deliberate and merges only after the suite passes ([ADR-0005](../docs/adr/0005-model-layer-pydantic-ai.md) rule 2).

## What's not here yet

| Missing | Where it's tracked |
|---|---|
| The endpoint profile read from a file, the key from Windows Credential Manager, the preflight and the real system prompt | Workboard T-28 |
| A fake of Microsoft's server in its real request shape, so the whole session runs end to end under Microsoft's policy | Workboard T-29 |
| A snapshot and undo store, and the audit log on disk | Workboard T-30 |
| The push of events into the window with `run_js`, and the window itself. They live in the window-shell spike for now and move into the app shell | Workboard T-31 |
| Pinning the settings sources fastmcp reads from the environment | Workboard T-21 |
| Keeping the server's view of the model current | Workboard T-25 |
| Impact notices on deletes, and the second prompt for risky changes | Workboard T-22 and T-23 |
