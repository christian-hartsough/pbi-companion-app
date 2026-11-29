# 0005. Model layer: Pydantic AI on the official Claude SDK

- **Status:** Accepted (2026-11-28). It decides [D-05](../brainstorm/open-questions.md#d-05) and amends rule 4 of [ADR-0004](0004-claude-first-chatgpt-later.md).
- **Date:** 2026-11-28
- **Related:**
  - workboard T-02;
  - [ADR-0001](0001-single-llm-endpoint-no-fallback.md) (one endpoint, no fallback) and [ADR-0004](0004-claude-first-chatgpt-later.md) (one model interface);
  - the [model-layer comparison](../architecture/model-layer-sdks-vs-pydantic-ai.md);
  - the [limit-test spike](../../spikes/pydantic-ai-limits/README.md), whose code now lives in [`core/`](../../core/README.md);
  - the [tool surface](../architecture/mcp-tool-surface.md) and the [packaging check](../../spikes/packaging/README.md).

## Context

D-05 asked how the app talks to the model. Two routes were on the table:
- **The official Claude and MCP SDKs, with our own loop.** We write the agent loop, streaming, tool calls, the MCP client and the approval plumbing.
- **Pydantic AI on top of the same SDKs.** It supplies those pieces, and we attach our governance to its extension points.

LangChain was dropped earlier (decision log row 19).

Decision log row 19 set the direction, Pydantic AI, on condition that it hit no wall in the deepest controls (rule R-14: no recommendation until every major variable is vetted). The last checks ran on 2026-11-28.

| Variable | Result | Evidence |
|---|---|---|
| Our deepest governance controls | Buildable on Pydantic AI's extension points. Offline: 53 of 53 on Linux, 46 of 46 on Windows | [Test catalog](../testing/README.md) |
| One endpoint, no fallback ([ADR-0001](0001-single-llm-endpoint-no-fallback.md)) | Fallback features are opt-in and banned by a static test. Pydantic AI adds no retries of its own; the SDK's bounded retries go to the same endpoint and model | [Limit tests](../../spikes/pydantic-ai-limits/README.md#what-we-learned) |
| The real Claude API | 3 of 3 live: thinking and effort, an approval round trip, caching, auth errors. Out of credit is now its own error class | Live tier, T-14 |
| All seven Claude hosts | Wire-tested offline | `test_hosts.py` |
| Microsoft's real MCP server, through Pydantic AI's MCP client | Tool list; reads and refusals 22 of 22; governed writes all passed | [Tool surface](../architecture/mcp-tool-surface.md), T-15 |
| Packaging | Both routes run frozen, and Defender found no threats. Pydantic AI adds 8.5 MB (61.9 against 53.4) and about 1.2 s of startup | [Packaging check](../../spikes/packaging/README.md#results), T-18 |
| Token cost | Identical on both routes: Pydantic AI sends Microsoft's tool definitions unchanged. 31,835 tokens per request at Tier 1 | T-19 |
| Licenses | Pydantic AI brings 13 more packages (45 against 32), all permissive: MIT, Apache-2.0, ISC, BSD. Nothing copyleft on either route | Package metadata, 2026-11-28 |
| Network | No connection except to the endpoint, on Linux and Windows | `test_no_network_connections_except_the_endpoint` |

## Decision

1. **The model layer is Pydantic AI** (`pydantic-ai-slim[anthropic,mcp]`) on the official Anthropic SDK. Microsoft's MCP server is reached through Pydantic AI's `MCPToolset` over stdio.
2. **Versions are pinned.** An upgrade is deliberate, and it merges only after the limit suite passes. MCP changes also need the Windows probes. Pydantic AI 2.x renamed APIs between releases ([PH-05](../../WORKBOARD.md#4-potholes)), so the suite is the upgrade gate.
3. **Governance stays ours, at one checkpoint:**
   - every tool call passes our `WrapperToolset`;
   - two capability hooks cover the defaults that differ from our spec: a cut-off tool call stops the turn, and invalid arguments are audited;
   - our approval ledger binds each approval to the exact arguments and allows one use. Pydantic AI's own "approved" flag is never trusted alone.
4. **Fallback features stay off:**
   - no `FallbackModel`, `ModelFallback` or `RetryOnModelErrors`;
   - no server-side `fallbacks`, so a refused request is not re-run on another model ([D-02](../brainstorm/open-questions.md#d-02)).
   - A static test enforces this.
5. **Only the endpoint adapter imports provider modules:** `anthropic`, `pydantic_ai.models.anthropic` and `pydantic_ai.providers`. Governance and core code import provider-neutral Pydantic AI only. A static test enforces this.
6. **This amends ADR-0004, rule 4.** The "one internal interface that we own" becomes Pydantic AI's provider-neutral layer (agent, messages, toolsets, events, errors), with our governance wrapped around it. We own the wrappers and the adapter, not the loop. The ChatGPT version adds Pydantic AI's OpenAI model and its own validation. ADR-0004's other rules stand, including "an alternative, never a fallback".

## Consequences

**Easier**
- **Far less of our own code.** The loop, streaming events, tool calling, the MCP client, deferred approvals and the error classes come with the library. For a one-person project that is the deciding factor.
- **The ChatGPT version starts mostly built.** Governance runs unchanged on a non-Claude model (a parity test shows it).

**Harder, and accepted**
- **API churn:** pinned versions, with the suite as the upgrade gate (rule 2).
- **More to ship:** 13 more packages, 8.5 MB, and about 1.2 s more startup. The window opens first and loads the model layer behind it (T-04).
- **Two library defaults differ from our spec;** one hook each fixes them, and tests pin both. Pydantic AI also trusts its resume path for approvals, so the ledger is mandatory.
- **fastmcp reads `FASTMCP_*` variables and a `.env` file** in the working directory. The app pins both (workboard T-21) [Planned].
- **Telemetry hooks exist** (OpenTelemetry, a Logfire shim) but are off. The no-network test keeps them off.
- **Not caused by this choice, but due now:** the tool definitions cost about 32,000 tokens per request on either route, so the tool list is cached ([tool surface §1](../architecture/mcp-tool-surface.md#1-what-the-server-reports), decision log row 30). Further cuts are T-20.

## Alternatives considered

| Option | Outcome | Why |
|---|---|---|
| The official SDKs with our own loop | Rejected | It runs the same SDK and costs the same tokens. It is 8.5 MB smaller and about 1.2 s faster to start. But we would write and maintain the loop, streaming, tool calls, the MCP client, the approval plumbing and the error mapping, and redo much of it for the ChatGPT version. |
| LangChain | Rejected earlier (decision log row 19) | A larger surface than we need, with the same need to wrap governance around it. |
| No framework for MCP, with Pydantic AI for the model only | Not needed | `MCPToolset` worked against Microsoft's real server in every step of T-15. |

## How we will verify it

- **The limit suite** (offline, live, and the Windows probes) runs on every dependency upgrade, and later in CI (T-05, rule R-07).
- **Static tests:** only the adapter imports a provider SDK; no fallback feature is used anywhere.
- **The network test:** the app contacts nothing but the configured endpoint, on Windows too.
- **The real-server policy test:** every operation Microsoft's server lists has a class. Re-running the probe after a server upgrade flags new ones.
- **The packaging check and token count** run again when dependencies or Microsoft's server version change.
