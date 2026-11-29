# Architecture Decision Records

One decision per file. Numbered, never renumbered. A decision that changes gets a new ADR that supersedes the old one, so the history stays readable.

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](0001-single-llm-endpoint-no-fallback.md) | Exactly one LLM endpoint; no fallback | Accepted | 2026-11-26 |
| [0002](0002-ui-architecture-python-core-webview2.md) | Product UI: Python core with a TypeScript interface in a native WebView2 window | Accepted | 2026-11-27 |
| [0003](0003-deployment-tiers-and-file-storage.md) | Deployment tiers, one user per machine, and where files live | Accepted | 2026-11-27 |
| [0004](0004-claude-first-chatgpt-later.md) | Claude now; a ChatGPT version later behind one model interface | Accepted | 2026-11-27 |
| [0005](0005-model-layer-pydantic-ai.md) | Model layer: Pydantic AI on the official Claude SDK | Accepted | 2026-11-28 |
| [0006](0006-window-shell-and-chat-page.md) | Window shell and chat page: pywebview, a push bridge, and a chat page of our own | Proposed | 2026-11-29 |

For a one-table summary of every decision, including smaller ones that don't need a full ADR, see the [decision log](../decisions.md).

Start new records from [0000-template.md](0000-template.md). Status values: **Proposed**, **Accepted**, **Superseded by NNNN**, **Rejected**.

Where decisions come from: items in [open-questions.md](../brainstorm/open-questions.md) graduate to an ADR once someone makes the call.
