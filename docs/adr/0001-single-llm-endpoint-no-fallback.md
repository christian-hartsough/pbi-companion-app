# 0001. Exactly one LLM endpoint; no fallback

- **Status:** Accepted
- **Date:** 2026-11-26
- **Deciders:** Project owner
- **Related:** [LLM endpoint spec](../architecture/llm-endpoint.md) · [Enterprise Readiness Brief §5](../enterprise/enterprise-readiness-brief.md#5-the-llm-endpoint) · open questions [D-01](../brainstorm/open-questions.md#d-01), [D-02](../brainstorm/open-questions.md#d-02), [D-16](../brainstorm/open-questions.md#d-16)

## Context

The POC uses Anthropic as its primary provider and switches automatically to OpenAI when Anthropic credits run out (if an OpenAI key is set), with Azure OpenAI available as an alternative primary ([feature inventory §21](../feature-inventory.md#21-llm-providers--fallback)). That is convenient for one developer. For an enterprise it causes problems:

- **A second data processor, silently.** The fallback sends model metadata, and in Full Model Access model data, to a provider nobody approved for that conversation. Data-processing agreements, vendor-risk reviews and DPIAs are written per processor.
- **No single kill switch.** Revoking the primary credential does not stop AI usage if a fallback key exists.
- **Inconsistent behavior.** Models differ in tool calling, DAX quality and refusal behavior. The governance layer and the evaluations would need validating twice, and the audit trail has to answer "which model made this change?"
- **Surprise cost and lost caching.** A second account gets billed, and prompt caches are per model, so a switch throws away cached context.

The goal is deliberately unclever: a person, or their IT department, plugs in one endpoint, and that is the only place the app's requests ever go.

## Decision

1. **Exactly one active endpoint.** The configuration schema has one endpoint object and no field for a second one. Unknown fields are rejected, so a fallback cannot be added by hand.
2. **No built-in default.** A fresh install has no endpoint. Until one is plugged in, AI features are off and local features work.
3. **No automatic rerouting.** The app never contacts another LLM host and never substitutes another model. It does not enable provider-side model fallbacks (for example the Claude API's server-side `fallbacks` parameter) unless a later ADR changes this ([D-02](../brainstorm/open-questions.md#d-02)). The model ID in the profile is sent verbatim on every request.
4. **Retries are not fallback.** Transient failures (rate limits, overload, connection errors) may be retried against the *same* endpoint and model, a bounded number of times (`request.max_retries`, default 2, can be 0), honoring `retry-after`.
5. **Fail closed, stay useful.** When the endpoint is unavailable, the current agent turn ends with a classified error, drafts and pending work are preserved, and AI features show as paused. Local features keep working: Workshop editing and Apply, validation, the Health scorecard, the Model map, History and Undo, exports.
6. **Switching is explicit.** Changing the endpoint is a deliberate Settings action or an admin policy change. It is recorded in the audit log and starts a new conversation by default, so earlier transcript content is not replayed to a different endpoint without consent.
7. **Resilience belongs to the endpoint owner.** An organization that needs high availability puts it behind its own gateway, where its own governance applies. The app's guarantee is client-side: it talks only to the configured URL.

## Consequences

**Easier**
- One processor to approve, one DPA, one cost center, one place to revoke access.
- One behavior to test and evaluate. The audit trail names the endpoint and model behind every change.
- A simpler mental model for users: one status card, one thing to fix when it breaks.

**Harder, and accepted**
- A provider outage makes AI features unavailable until it recovers or someone plugs in a different endpoint. Accepted: the app stays useful without AI, and high availability is available through a gateway.
- People with both a personal and an enterprise endpoint must re-plug to change. That friction is the point.

## Alternatives considered

| Option | Outcome | Why |
|---|---|---|
| Ordered fallback chain (POC behavior) | Rejected | Silent second processor; bypasses the kill switch; doubles the test matrix. |
| Fallback after an explicit prompt ("endpoint down, switch to X?") | Rejected for v1 | Still requires a second configured and approved processor, and consent prompts shown under pressure get clicked through. |
| Several saved endpoint profiles with a manual switcher | Rejected for v1 | A fallback with extra steps. One slot; plugging in a new endpoint replaces it. Might return for developer builds only ([D-16](../brainstorm/open-questions.md#d-16)). |
| Same endpoint, different model on refusal (server-side `fallbacks`) | Off; open | Keeps the processor but changes the model, and enterprise approvals are often per model. Only some hosts offer it, so behavior would differ by host. Tracked as [D-02](../brainstorm/open-questions.md#d-02). |
| Failover inside an organization's gateway | Out of scope for the client | Allowed if the endpoint owner configures it. It is invisible to the app and governed by the gateway owner. |

## How we will verify it

- **Schema:** `additionalProperties: false` at every level; no fallback, secondary or endpoints field; `model_substitution` accepts only `"never"`. [`tools/validate_config.py`](../../tools/validate_config.py) keeps negative tests for each.
- **Code:** one endpoint client per app session, built from one profile. No code path constructs a second client while one is active (code review checklist item).
- **Egress test:** an integration test runs a session through a recording proxy and asserts the only LLM host contacted is the configured one, including during forced failures.
- **Error tests:** every failure class in the [spec](../architecture/llm-endpoint.md#9-failure-handling) maps to "retry the same endpoint" or "fail closed", never to another host or model.
