# Pydantic AI limit tests (workboard T-14)

**Question:** Pydantic AI would save us a lot of work as the model layer ([D-05](../../docs/brainstorm/open-questions.md#d-05)). Does it hit a wall on any of the deepest controls we plan to have?

**Answer so far (2026-11-27): no wall found offline.**
- **46 of 46** tests pass, stable across three full runs.
- **Two library defaults differ from our spec**, and one small hook of ours fixes each.
- **Three things are still unvetted** (see [the end of this page](#not-yet-vetted)). Under rule R-14, they block a recommendation until they're checked.

## How the test works

Nothing inside Pydantic AI is mocked. The real library runs against stand-ins for the outside world.

| Real | Fake |
|---|---|
| The Pydantic AI agent loop, toolsets and hooks | The Claude endpoint: a local server that plays scripted responses (errors, refusals, cut-off tool calls, stalls, dropped connections) and **records every request it receives** |
| The official Anthropic SDK, all seven host clients | The Power BI modeling MCP server: a separate stdio process shaped like Microsoft's (one tool per object type, with an `operation` argument). It **logs every write** and carries canary strings that prove what crossed the egress boundary. |
| Pydantic AI's MCP client (`MCPToolset`, over stdio) | |
| Our governance prototype (`harness/governance.py`) | |

In most tests the fake model **misbehaves on purpose**: it calls hidden tools, falls for a prompt injection, gets forged approvals, or sends broken arguments. A control only passes if it holds whatever the model does.

## Run it

```text
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                       # offline suite, about a minute, no key needed

# Optional live tier against the real Claude API (a few cents):
RUN_LIVE=1 ANTHROPIC_API_KEY=... .venv/bin/python -m pytest -m live
```

## Results

**Approvals and the checkpoint** (brief §8: enforced in code, not prompts)

| Control | Result |
|---|---|
| A write pauses for a person, then runs exactly once, after a snapshot | Pass |
| Parallel calls: reads run, writes wait; partial approval; all results return in one message (Anthropic's requirement) | Pass |
| A forged approval (the resume code claims approval the person never gave) is refused | Pass, **with our own approval ledger.** Pydantic AI trusts whatever the resume code passes in, so the ledger is required, not optional. |
| An edited approval runs the edit; arguments swapped after approval are refused | Pass (our ledger) |
| Approvals are single-use: a double click or replay never writes twice | Pass (our ledger) |
| A pending approval survives an app restart (the transcript is saved, a new process resumes) | Pass |

**Modes**

| Control | Result |
|---|---|
| Read only refuses writes on a tool that both reads and writes | Pass. Our wrapper inspects arguments on every call. |
| Switching to Read only after approval still blocks the write | Pass. Policy is re-checked at execution time. |

**Egress and visibility** (brief §4)

| Control | Result |
|---|---|
| At Tier 1 the data tool is never offered; calls to hidden or unknown tools never run; no model data leaves (canary absent from every request) | Pass. The hidden tool is reported to the model as "unknown", so it isn't revealed. |
| Calls to hidden or unknown tools are still auditable | Pass, from the run history (outcome "retried") |
| Tier 2 control case: the data canary does reach the model | Pass |
| A prompt injection hidden in model metadata can't skip approval | Pass |

**Guard and tool failures**

| Control | Result |
|---|---|
| The runtime guard blocks remote connections, and the model sees why and adapts | Pass |
| A failed snapshot blocks the write (fail closed) | Pass |
| An MCP tool error reaches the model and the turn continues (a known POC limitation) | Pass, library default |
| A hung tool times out and the turn continues (a known POC limitation) | Pass, our wrapper's timeout |

**Endpoint and wire** (ADR-0001, endpoint spec §8–9)

| Control | Result |
|---|---|
| On the wire: model sent verbatim; streaming; `max_tokens`; adaptive thinking; effort; no `fallbacks`; no sampling parameters | Pass |
| Our audit hook captures exactly what the server received, request for request | Pass |
| No network connections except the configured endpoint (no telemetry or update checks) | Pass |
| 400, 401, 403 and 404 are never retried | Pass (4 tests) |
| Overload retries are bounded by `max_retries` and stay on the same model and path | Pass |
| A transient 500 followed by success | Pass |
| Rate-limit details (`retry-after`, request ID) reach us | Pass |
| A refusal is reported with its category and explanation, and never rerouted | Pass |
| A tool call cut off by the output limit never runs, and the run stops (spec: offer Continue) | Pass, **with our hook.** The library default re-asks the model instead. |
| The library default is pinned by a test, so an upgrade that changes it is noticed | Pass |
| Malformed tool arguments never run, and the audit records them | Pass (audit via our hook) |
| Repeated malformed calls stop at the retry budget | Pass |
| A connection cut mid-tool-call: nothing runs, nothing is replayed | Pass |
| Cancel stops a stalled stream within two seconds of the click | Pass |
| A stalled endpoint times out | Pass |
| Token usage, including cache reads and writes, is reported | Pass |
| Streamed text reaches the app as it arrives | Pass |

**Hosts and structure** (ADR-0004)

| Control | Result |
|---|---|
| All seven Claude hosts work: Claude API, Foundry with Entra ID sign-in, Claude Platform on AWS, Claude on Google Cloud, Bedrock, Vertex, gateway | Pass, **including the two hosts missing from Pydantic AI's own list** |
| Every host profile is valid under our endpoint contract | Pass |
| Only the endpoint adapter imports a provider SDK | Pass |
| No fallback feature is used anywhere (static check) | Pass |
| The governance layer works unchanged with a non-Claude model | Pass |

## What we learned

1. **No walls.** Every control was buildable on Pydantic AI's extension points: a `WrapperToolset` for the tool-call checkpoint, plus two hooks (`after_model_request`, `on_tool_validate_error`).
2. **Pydantic AI trusts the resume path's approvals.** A write runs if the code resuming the run says it's approved. Our own ledger (tied to the exact arguments, single use) is what makes approvals tamper-proof.
3. **Two defaults differ from our spec**, and each takes one hook to fix:
   - **A tool call cut off by the output limit:** the library tells the model the arguments were invalid JSON and asks again. It raises `IncompleteToolCall` only after the retry budget runs out. Our hook stops the run instead, as spec §9 requires.
   - **Calls with invalid arguments** never reach the toolset checkpoint. Our hook audits them, then lets the model correct itself.
4. **Fallback features exist, but all are opt-in:** `FallbackModel`, the `ModelFallback` capability, and the `RetryOnModelErrors` capability. Anthropic's server-side `fallbacks` can only be sent via `extra_body`. The static test bans all of them.
5. **Pydantic AI adds no retries of its own.** The SDK's `max_retries` governs. One documented re-send exists, read from the source but not exercised here: if Anthropic rejects a stale reasoning block, Pydantic AI re-sends once, to the same endpoint and model, with a warning. Our audit hook would capture it.
6. **Host coverage is wider than documented.** Claude Platform on AWS and Claude on Google Cloud work, because their clients subclass the standard one.
7. **Outside facts moved, again (PH-05).** Pydantic AI 2.x changed APIs our earlier research described:
   - `MCPServerStdio` is now `MCPToolset`.
   - `run_stream_events()` is now a context manager.
   - `usage` is now a property, not a method.
   - The MCP SDK 2.x renamed `FastMCP` to `MCPServer`.

   So we pin versions (`requirements.txt`) and use this suite as the upgrade regression test.
8. **MCP SDK 2.x hides the text of unexpected exceptions** from the model, which is a safe default. A server must raise `ToolError` for messages the model should see. Whether Microsoft's server reports errors well is part of the Windows check below.
9. **Cosmetic:** Pydantic AI prints a promotional banner in terminals. It makes no network calls, and `PYDANTIC_AI_NO_BANNER=1` turns it off.

## Not yet vetted

Rule R-14: no recommendation while a major variable is unvetted. These remain:

| Variable | Why it matters | How to vet it |
|---|---|---|
| The real Claude API through Pydantic AI: thinking and effort accepted, a real tool-call round trip, caching that actually reads | The fake speaks the wire format, but it isn't Claude | The live tier above. It needs a key and costs a few cents. |
| Microsoft's real Power BI Modeling MCP server, through `MCPToolset` | The fake mimics its shape; the real one is a separate Windows program with its own error behavior | One run on the Windows machine with Power BI Desktop open. Fold it into the T-04 shell spike. |
| Packaging Pydantic AI and the MCP client into the signed Windows app (size, antivirus) | Supply chain and antivirus friction (brief §12) | Part of the T-04 shell spike |

## Layout

| Path | What it is |
|---|---|
| `harness/fake_anthropic.py` | The scripted fake Claude server; it records every request |
| `harness/fake_pbi_mcp.py` | The fake Power BI modeling MCP server (stdio), with write logs and canaries |
| `harness/governance.py` | The governance prototype: checkpoint, approval ledger, audit, hooks. It imports no provider SDK. |
| `harness/endpoint.py` | The endpoint adapter: one profile becomes one Claude client. It's the only module that imports a provider SDK. |
| `harness/scenario.py` | The test rig that wires everything into one agent |
| `tests/` | The tests: governance, wire and endpoint, hosts, static rules, and the live tier |

**Versions tested:** pydantic-ai-slim 2.76.0, anthropic 2.14.0, mcp 2.3.0, fastmcp-slim 4.2.6, Python 3.13.18, on Linux (cloud session).
