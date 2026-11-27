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

The fake MCP server is **not** Microsoft's: see [which Power BI MCP server the tests use](../../docs/testing/README.md#which-power-bi-mcp-server-do-the-tests-use).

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

- **Offline: 46 of 46 pass,** stable across three runs and a fresh install of the pinned requirements.
- **Live:** 1 of 3 passed against the real Claude API (a real 401 is classified correctly). The other two are waiting for a key.

Every test, what it proves, the requirement it covers and its latest result are in the **[test catalog](../../docs/testing/README.md#catalog-pydantic-ai-limit-suite)**.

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
| The real Claude API through Pydantic AI: thinking and effort accepted, a real tool-call round trip, caching that actually reads | The fake speaks the wire format, but it isn't Claude | Partly done: a real 401 is classified correctly. The other two live tests need `ANTHROPIC_API_KEY` as an environment variable (workboard PH-10). |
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
