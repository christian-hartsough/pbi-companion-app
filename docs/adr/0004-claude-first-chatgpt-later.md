# 0004. Claude now; a ChatGPT version later behind one model interface

- **Status:** Accepted. Rule 4 amended by [ADR-0005](0005-model-layer-pydantic-ai.md) (2026-11-28).
- **Date:** 2026-11-27
- **Related:** open question [D-01](../brainstorm/open-questions.md#d-01) (decided by this ADR) and [D-05](../brainstorm/open-questions.md#d-05) (decided by [ADR-0005](0005-model-layer-pydantic-ai.md)) · [ADR-0001](0001-single-llm-endpoint-no-fallback.md) · [Endpoint spec §2](../architecture/llm-endpoint.md#2-scope-claude-now-a-chatgpt-version-later)

## Context

D-01 asked which endpoints can be plugged in: Claude on any host, or any LLM. The answer is Claude for now, with a version for OpenAI's GPT models (a "ChatGPT version") later. Many organizations standardize on Azure OpenAI, so a GPT version widens who can adopt the app. Supporting both from day one would double the evaluation and governance testing before there is a pilot.

## Decision

1. **v1 supports Claude only,** on any Claude host the endpoint spec lists: the Claude API, Claude Platform on AWS, Claude on Google Cloud, Bedrock, Vertex, Microsoft Foundry, or a gateway that speaks the Anthropic Messages API.
2. **A ChatGPT version comes later:** OpenAI's GPT models through OpenAI or Azure OpenAI, plugged in as another endpoint type.
3. **It is an alternative, never a fallback.** One endpoint at a time, per ADR-0001. An organization picks Claude or GPT; the app never switches between them.
4. **Build for it now.** *(Amended by [ADR-0005](0005-model-layer-pydantic-ai.md): the interface is Pydantic AI's provider-neutral layer, and we own the governance wrapped around it and the endpoint adapter.)* The core talks to the model only through one internal interface that we own: send messages and tools, stream events, report usage, classify errors. The Claude adapter implements it in v1, and an OpenAI adapter implements it later. Governance, approvals, audit and the interface never see provider-specific types.
5. **Each provider earns its place.** A provider is offered only after its own validation: tool-calling tests and evaluations on our modeling tasks. Behaving the same as Claude is a release gate, not an assumption.
6. **The schema grows when the time comes.** The v1 `provider` list stays Claude-only. The ChatGPT version adds providers (for example `openai` and `azure_openai`) and their sign-in methods, with a schema version bump.

## Consequences

**Easier**
- v1 ships with one model behavior to build, test and explain to reviewers.
- The ChatGPT version later needs no rework of governance, approvals or audit.

**Harder, and accepted**
- We will maintain two adapters once the ChatGPT version exists.
- Some features may be Claude-only (prompt caching works differently across providers, for example). The endpoint's capability card shows what's available rather than hiding the difference.
- The internal interface is code we own.

## Alternatives considered

| Option | Outcome | Why |
|---|---|---|
| Any LLM from day one | Rejected for v1 | Doubles testing before a pilot, and features drop to what every provider shares. |
| Claude only, permanently | Rejected | A ChatGPT version is wanted. |
| Let a multi-provider framework be the interface | Chosen later: [ADR-0005](0005-model-layer-pydantic-ai.md) (Pydantic AI) | Decided by D-05 / T-02 on 2026-11-28, after the limit tests. |

## How we will verify it

- **Import rule:** only adapter modules import a provider SDK. Core and governance code import our interface only.
- **Fake provider:** contract tests run the core against a fake provider, so the interface is exercised without any vendor.
- **When the ChatGPT work starts:** adding the OpenAI adapter must require no change to governance code. If it does, the interface was wrong, and gets fixed there.
