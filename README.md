# PBI Companion

> Working title. The proof of concept was called **Reaper** and its agent **Jack**. Naming is an open question ([D-03](docs/brainstorm/open-questions.md#d-03)).

A Windows desktop companion for Power BI Desktop. An AI agent proposes semantic-model and report changes, Microsoft's Power BI Modeling MCP server executes them, and the app governs every call.

**Status:** brainstorm / pre-development. There is no application code yet. This repo tracks the design conversation and the decisions that come out of it, and will hold the build once it starts.

## Principles

1. **Claude proposes, the MCP executes, the app governs.** The model never touches Power BI directly. Every tool call passes one guarded choke point: allowlist, approval, snapshot, audit.
2. **One endpoint, plugged in, no fallback.** The app talks to exactly one LLM endpoint, personal or enterprise, that someone deliberately configured. If it is down, AI features pause. Nothing reroutes. ([ADR-0001](docs/adr/0001-single-llm-endpoint-no-fallback.md))
3. **Metadata by default, data by policy.** Only model metadata leaves the device unless an administrator explicitly allows more.
4. **Enforced in code, not in prompts.** Approvals, read-only mode and policy limits are checks in code paths, not instructions to the model.
5. **Useful without AI.** Health checks, the model map, the DAX Workshop, validation and undo run locally and keep working when the endpoint does not.

## Repository map

| Path | What lives there |
|---|---|
| [`docs/feature-inventory.md`](docs/feature-inventory.md) | Baseline feature inventory imported from the POC: the "what". |
| [`docs/enterprise/enterprise-readiness-brief.md`](docs/enterprise/enterprise-readiness-brief.md) | The document a security, IT or governance reviewer reads to approve the app. |
| [`docs/architecture/llm-endpoint.md`](docs/architecture/llm-endpoint.md) | Spec for the plug-in endpoint: hosts, auth, preflight, failure behavior. |
| [`docs/adr/`](docs/adr/) | Architecture decision records, one decision per file. |
| [`docs/brainstorm/open-questions.md`](docs/brainstorm/open-questions.md) | Decision backlog with options, recommendations and status. |
| [`docs/brainstorm/sessions/`](docs/brainstorm/sessions/) | Dated notes from each working session. |
| [`config/`](config/) | JSON Schemas and commented examples for endpoint profiles and endpoint policy. |
| [`tools/validate_config.py`](tools/validate_config.py) | Checks the examples against the schemas and proves bad configs (including fallbacks) are rejected. |

## How we work

```text
idea -> open question (D-xx) -> decision (ADR) -> spec -> build
```

- Brainstorm notes go in `docs/brainstorm/sessions/YYYY-MM-DD-topic.md`.
- Anything that needs a call becomes a numbered item in `open-questions.md`, with a recommendation.
- Once decided, it becomes an ADR. Specs and the brief link to ADRs instead of restating them.
- Status tags used across the docs: **[POC]** exists in the proof of concept, **[Planned]** proposed here and not built, **[Open]** needs a decision.

## Checking the config contracts

```text
pip install "jsonschema>=4.18"
python tools/validate_config.py
```

## Next up

- Decide D-01 (Claude on any host vs. any LLM), D-04 (UI shell) and D-05 (agent framework). They shape everything downstream.
- Walk the feature inventory section by section and tag each feature v1 / later / cut.
