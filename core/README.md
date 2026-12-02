# The core

The Python core of the app ([ADR-0002](../docs/adr/0002-ui-architecture-python-core-webview2.md)): everything that matters for safety. The window only displays what the core pushes to it, and it can answer an approval card only through the core.

**Status (2026-11-29): T-29, T-30 and T-31 done for the core's side.** The model layer, governance, Microsoft's server policy and launch, the session, endpoint profile, preflight, a Contoso fake in Microsoft's real request shape, and durable audit / snapshot / undo stores are built and tested offline. A scripted session runs propose → approve → write → undo under `PowerBIGovernance`, with paired audit events on disk. The window talks to this Session through [`shell/`](../shell/README.md) and [`interface/`](../interface/README.md). [What's missing](#whats-not-here-yet) lists the rest.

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
| [`companion/profile.py`](companion/profile.py) | Loads and validates an endpoint profile (JSONC). Resolves machine policy, then the user profile, then a developer override. |
| [`companion/secrets.py`](companion/secrets.py) | Resolves `credman:`, `env:` and `dpapi:` references. The key never comes from a profile file. |
| [`companion/preflight.py`](companion/preflight.py) | Preflight and the capability card: schema, policy, credential, reachability, then streaming and tool use. |
| [`companion/instructions.py`](companion/instructions.py) | The real instructions for the model: modes, what it may not do, how approval works. |
| [`companion/endpoint.py`](companion/endpoint.py) | The endpoint adapter: one profile becomes one Claude client. The **only** file that imports a provider SDK. Caches the tool list and the instructions on every request. Holds the preflight probes. |
| [`companion/agent.py`](companion/agent.py) | Wires the model, the governed toolset and the run-level hooks into one agent. The app and the tests both build it here. |
| [`companion/governance/`](companion/governance/) | The checkpoint: deny-by-default tool visibility, argument guards, mode re-checked when a call runs, the approval ledger, a fail-closed snapshot store (50 per file), History Change Log store (`history/{file_key}/ledger.json`, 200 per file), undo recipes, a timeout, and paired audit events on disk with redaction. Before-state for each write is per call, never shared across concurrent writes. Imports nothing provider-specific. |
| [`companion/powerbi/policy.py`](companion/powerbi/policy.py) | What each of Microsoft's 233 operations is: a read, data, a write, or blocked. Anything unlisted is refused. |
| [`companion/powerbi/server.py`](companion/powerbi/server.py) | Starts Microsoft's server: the pinned binary, documented flags only, no secrets in its environment, and only after a person has accepted its license. |
| [`companion/powerbi/connection.py`](companion/powerbi/connection.py) | App-managed Connect / Disconnect and the T-25 reconnect policy (`ensure_fresh` before snapshot, undo, impact). |
| [`companion/session.py`](companion/session.py) | The window's conversation with the core: `send`, `respond` and `undo` in, numbered AG-UI events out. |
| [`rig/`](rig/) | The contract-test rig: a fake Claude server, an invented-shape Power BI fake, and Microsoft's request-shape Contoso fake (`fake_real_mcp.py`). Not shipped. |
| [`tests/`](tests/) | Offline tests, each listed in the [test catalog](../docs/testing/README.md#catalog-the-cores-tests) with what it proves. |

The package is called `companion` after the working title. Naming is an open question ([D-03](../docs/brainstorm/open-questions.md#d-03)), and a rename is mechanical.

## The rules the code enforces

Each has a test, and the [security checks index](../docs/testing/README.md#security-and-safety-checks-at-a-glance) says what each one guards against.

- **One endpoint, no fallback** ([ADR-0001](../docs/adr/0001-single-llm-endpoint-no-fallback.md)). One client, one model. A refusal or an outage is reported, never rerouted. A static test bans every fallback feature.
- **Only the endpoint adapter imports a provider SDK** ([ADR-0004](../docs/adr/0004-claude-first-chatgpt-later.md), [ADR-0005](../docs/adr/0005-model-layer-pydantic-ai.md)). A static test enforces it, so the ChatGPT version later is a new adapter and nothing else.
- **Secrets never live in the profile file** ([decision log row 5](../docs/decisions.md)). Keys come from Windows Credential Manager (`credman:`), or `env:` for personal and developer use only.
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
| Pinning the settings sources fastmcp reads from the environment | Workboard T-21 |
| ~~Keeping the server's view of the model current~~ **Done (T-25 / row 54):** reconnect before snapshot, undo, impact | Live Desktop proof still Windows |
| ~~Product Session wiring for Microsoft's pinned server~~ **Done (T-33 / row 55)** in [`shell/`](../shell/README.md) (`--pbi real`); Session Connects when unpinned | Starting the binary + Desktop proof still Windows |
| Impact notices on deletes, and the second prompt for risky changes | Workboard T-22 and T-23 |
| DPAPI-encrypted secret files (`dpapi:`), and a live image-input probe on the capability card | Later; `dpapi:` refuses clearly today |
