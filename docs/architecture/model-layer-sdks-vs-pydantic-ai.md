# How the app talks to the model: official SDKs vs. Pydantic AI

- **Status:** v1.0, researched 2026-11-27
- **Decided:** [D-05](../brainstorm/open-questions.md#d-05) / workboard T-02 by [ADR-0005](../adr/0005-model-layer-pydantic-ai.md) on 2026-11-28: Pydantic AI on the official Claude SDK
- **Related:** [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) (no fallback) · [ADR-0004](../adr/0004-claude-first-chatgpt-later.md) (Claude now, ChatGPT later) · [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) (core and UI)

## 1. The short version

- **Both routes use the same official Claude clients underneath.** Pydantic AI doesn't replace Anthropic's SDK; we hand it the SDK client for the host (Bedrock, Vertex, Foundry and so on).
- **So the real question is who runs the agent loop, and how much comes built in.** With the SDKs we write the loop, approvals, MCP wiring, test fakes and UI events ourselves. Pydantic AI ships those.
- **On paper it's close.** Pydantic AI saves a lot of building for a one-person project with a ChatGPT version planned. The SDK route gives the fewest layers and the most direct control.
- **Update, same day:** instead of building both routes, we stress-tested Pydantic AI against our deepest controls. **No wall offline: 46 of 46 pass** (section 7). Several cells below were corrected by that test.

## 2. What each route looks like

```text
Official SDK route                          Pydantic AI route
------------------                          -----------------
Our agent loop (we write it)                Pydantic AI agent loop
  ├─ our approval pause/resume                ├─ approvals: ApprovalRequiredToolset
  ├─ our MCP wiring (mcp SDK)                 ├─ MCP servers as toolsets
  ├─ our message history types                ├─ provider-neutral message history
  └─ our test fake                            └─ TestModel / FunctionModel
        │                                           │
Our governance wrapper (guard, snapshots, audit) - the same code in both routes
        │                                           │
Anthropic SDK clients per host  ◄──── the same ────►  Anthropic SDK clients per host
(later: OpenAI SDK)                                  (later: its OpenAI provider)
```

## 3. What we build vs. what comes in the box

| Piece | Official SDK route | Pydantic AI route |
|---|---|---|
| Agent loop: stream, collect tool calls, return results, handle stop reasons | **We build** | In the box |
| Approval pause and resume across a UI round trip | **We build** | In the box: `ApprovalRequiredToolset`; the run ends with `DeferredToolRequests` and resumes with our decisions |
| Hiding write tools in Read-only mode | **We build** | In the box: `FilteredToolset` |
| Tool input validation (a truncated or invalid call never runs) | **We build** | In the box: arguments are validated before the tool runs |
| Connecting Microsoft's Power BI Modeling MCP server | **We build** with the MCP SDK | In the box: MCP servers are toolsets (stdio, SSE, HTTP) |
| Provider-neutral message history (for the ChatGPT version) | **We build** | In the box |
| Fake model for tests (T-12) | **We build** | In the box: `TestModel`, `FunctionModel`, and a switch that blocks real model calls in tests |
| Streaming events to the UI in AG-UI shape ([D-22](../brainstorm/open-questions.md#d-22)) | **We build** | In the box: `AGUIAdapter` |
| ChatGPT version adapter later | **We build** with the OpenAI SDK | Mostly in the box (OpenAI is a built-in provider; Azure details to confirm) |
| Governance wrapper: guard, snapshots, audit, policy | **We build** | **We build** (as a wrapper toolset) |
| Endpoint profile → the right Claude client | **We build** | **We build** (we construct the client and pass it in) |
| Our failure classes, from SDK errors | **We build** | **We build**, one layer further from the raw error |

## 4. Side by side on the D-05 factors

| Factor | Official SDK route | Pydantic AI route |
|---|---|---|
| **1. Who runs the tool loop** | We do, line by line | Pydantic AI does. Every tool still passes through our wrapper toolset, so the decisions stay in our code. |
| **2. No hidden retries or fallbacks** | Nothing extra. SDK retries are a setting; we never send the server-side `fallbacks` parameter. | **Has a built-in fallback** (`FallbackModel`, and a newer `ModelFallback` with refusal-based examples). It's opt-in, so we ban it with an import test (ADR-0001). |
| **3. Claude-specific features** | Available as soon as Anthropic ships them | Adaptive thinking and effort supported; prompt caching across the Claude API, Vertex, Foundry and Bedrock. Brand-new features may lag. Refusals: **confirmed**, raised as `ContentFilterError` with Anthropic's category and explanation. |
| **4. Error detail** | Typed SDK errors, directly | Wrapped by Pydantic AI; mapping to our failure classes to be tested |
| **5. Every Claude host** | A dedicated official client per host | We pass in the SDK client. **Confirmed for all seven hosts,** including Foundry with Entra ID sign-in, and Claude Platform on AWS and Claude on Google Cloud (not on Pydantic AI's own list, but they work). |
| **6. ChatGPT version later** | We write the whole adapter | Mostly built in |
| **7. Audit and debugging** | We see the exact request we send | One more layer; check we can still capture the exact request |
| **8. Dependencies and churn** | Two vendor SDKs | Adds Pydantic AI. It releases often (tested on 2.76.0; the 2.x line renamed several APIs our earlier research described), so we pin it and upgrade on purpose, with the limit suite as the regression test. |
| **9. Porting the POC** | Rewrite the loop | Rewrite the loop; the governance code ports into a wrapper toolset |
| **Telemetry** | None | None by default; its Logfire tracing is opt-in |
| **License** | MIT (Anthropic SDK) | MIT |

## 5. Risks and how we'd contain them

| Route | Risk | Containment |
|---|---|---|
| Pydantic AI | Its fallback features could creep in | An import test fails the build if `FallbackModel` or `ModelFallback` appears; rule R-12 already covers tooling |
| Pydantic AI | Refusals and errors arrive in a shape our failure classes don't expect | Tested: each failure class has a dedicated exception (rate limit, overload, timeout, refusal and more); map them in one place |
| Pydantic AI | Release churn and deprecations | Pin the version; upgrade deliberately, with the bake-off tests as a regression suite |
| Pydantic AI | Its types become our model interface, but ADR-0004 says "an interface we own" | Governance depends only on our own thin types; amend ADR-0004 to say the interface may be Pydantic AI's model layer |
| Pydantic AI | Brand-new Claude features arrive late | Escape hatch: drop to the SDK client for that call (to confirm in the bake-off) |
| SDK route | More code for one person to write and maintain | Keep the loop small; reuse the governance from the POC |
| SDK route | Subtle loop bugs: parallel tool calls, result ordering, partial streams | Contract tests against our fake model |
| SDK route | The ChatGPT adapter is entirely ours | It's later work (T-13), and ADR-0004's interface keeps it contained |

## 6. The bake-off (T-14)

Build the same thin slice both ways, in the Python core, on Linux (no Power BI Desktop needed):

> A streamed turn → Claude proposes a write through a fake MCP tool → the run pauses for approval → we approve → the write runs through our governance wrapper → the audit record is written → the turn continues.

Run it against the real Claude API (this needs a Claude API key) and a recording proxy.

| # | Check | Pass when |
|---|---|---|
| 1 | Every tool call goes through our wrapper | No tool runs without passing it; a truncated or invalid tool input never executes |
| 2 | No hidden retries or fallbacks | The proxy shows only the configured host and model, and retries never exceed `max_retries` |
| 3 | Errors and refusals arrive intact | Forced 401, 404 and 429 map to the right failure classes; a refusal (simulated with the fake model) is recognized |
| 4 | Audit sees the exact request | We can record what was sent, at the level our audit needs |
| 5 | Claude features take effect | Effort applies, and the second turn shows cache-read tokens |

Also record, for each route: how many lines of our own code it took, and how many packages it added.

**Decision rule.** If Pydantic AI passes all five, choose it: it removes the most work for one person, and most of the ChatGPT version comes with it. If it fails any of checks 1 to 3, choose the SDK route: those are safety checks, not conveniences.

## 7. Limit test results (2026-11-27)

Full results, findings and remaining checks: [spikes/pydantic-ai-limits](../../spikes/pydantic-ai-limits/README.md).

- **46 of 46 offline tests pass, stable across three runs.** They cover approvals, modes, egress, the runtime guard, tool failures, every endpoint failure class, cancellation, every Claude host, and the structural rules.
- **Approvals need our own ledger.** Pydantic AI trusts whatever the resume code says was approved.
- **Two defaults differ from our spec, each fixed with one hook.** A tool call cut off by the output limit is re-asked rather than stopped; calls with invalid arguments skip the toolset checkpoint, so they're audited from a hook.
- **Fallback features are opt-in** (`FallbackModel`, `ModelFallback`, `RetryOnModelErrors`) and banned by a static test. Pydantic AI adds no retries of its own.
- **Not yet vetted:** Microsoft's real MCP server and a packaged Windows build (T-15).
- **Since then, same day:**
  - 46 of 46 pass on Windows.
  - The first live run found a failure class the fake lacked: out of credit. Three more offline cases now cover it, making 49 of 49.
  - Live, 2026-11-28: 3 of 3 on Windows. T-14 is done.
  - Microsoft's real MCP server through Pydantic AI, 2026-11-28: tool list, reads and refusals, and governed writes all passed (T-15).
  - Packaged on Windows, 2026-11-28: both routes run frozen and Defender found no threats. Pydantic AI adds 8.5 MB and about 1.2 s of startup (T-18).
  - Token cost, 2026-11-28: identical on both routes, because Pydantic AI sends the tool definitions unchanged (T-19).
  - **Decision record: [ADR-0005](../adr/0005-model-layer-pydantic-ai.md), Accepted.**
  - The latest results are in the [test catalog](../testing/README.md).

## Sources

Checked 2026-11-27:
- [Pydantic AI: Anthropic models](https://pydantic.dev/docs/ai/models/anthropic/)
- [Pydantic AI: fallback models](https://pydantic.dev/docs/ai/api/models/fallback/)
- [Pydantic AI: model fallback capability](https://pydantic.dev/docs/ai/capabilities/model-fallback/)
- [Pydantic AI: deferred tools (approvals)](https://ai.pydantic.dev/deferred-tools)
- [Pydantic AI: toolsets](https://pydantic.dev/docs/ai/api/pydantic-ai/toolsets/)
- [Pydantic AI: AG-UI](https://pydantic.dev/docs/ai/integrations/ui/ag-ui)
- [Pydantic AI: testing](https://pydantic.dev/docs/ai/guides/testing)
- [Pydantic AI: Logfire](https://pydantic.dev/docs/ai/integrations/logfire/)
- [Pydantic AI: thinking](https://pydantic.dev/docs/ai/capabilities/thinking/)
- [Pydantic AI v1.56.0 release](https://newreleases.io/project/github/pydantic/pydantic-ai/release/v1.56.0)
- [Pydantic AI issue #3469: Azure-hosted Anthropic models](https://github.com/pydantic/pydantic-ai/issues/3469)
- Anthropic SDK capabilities: the bundled Claude API reference used in this session (cached 2026-11-03)
