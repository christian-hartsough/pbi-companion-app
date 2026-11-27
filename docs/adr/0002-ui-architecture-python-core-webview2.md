# 0002. Product UI: Python core with a TypeScript interface in a native WebView2 window

- **Status:** Accepted
- **Date:** 2026-11-27
- **Deciders:** Project owner
- **Related:** open questions [D-04](../brainstorm/open-questions.md#d-04), [D-19](../brainstorm/open-questions.md#d-19), [D-21](../brainstorm/open-questions.md#d-21), [D-22](../brainstorm/open-questions.md#d-22) · [Brief §7.3](../enterprise/enterprise-readiness-brief.md#73-local-ui-channel) · [Delivery plan](../plan/delivery-plan.md)

## Context

The POC's interface is built with Streamlit. That causes five problems for the product:

1. **It is a local web server.** It needs an open network port, which other machines can reach unless it is pinned to localhost, other users can reach on shared hosts, and malicious web pages can try to reach. That single fact produces the hardening list in brief §7.3.
2. **It runs in a browser tab.** Browser extensions can read page content. Closing the tab ends the session, two tabs share one Power BI connection, and Streamlit's usage statistics are on by default.
3. **Its execution model fights the app.** Streamlit reruns the page script on every click. This app is a long-running, streaming, multi-panel agent, and the POC carries workarounds for the mismatch: a "thinking lock", transcripts rendered in batches of 40, and a background event loop to hold the Power BI connection open.
4. **The interface hits a ceiling.** The two hardest pieces, the DAX editor and the model map, are already custom HTML/JavaScript. Dragging between panels, resizable docks and floating windows fight Streamlit's sandboxed components.
5. **It is heavy to package.** A large dependency tree means a bigger SBOM and a bigger executable for antivirus tools to flag.

We also surveyed alternatives on 2026-11-27 (table below), including Open WebUI, Python UI frameworks, desktop shells and buying instead of building.

## Decision

1. **Split the app into a Python core and a TypeScript interface.** The core owns everything that matters for safety: the agent loop, the one endpoint client, policy, the runtime guard, approvals, snapshots, audit, the MCP session and local storage. The interface only displays things and sends user actions. It contains no policy logic.
2. **The interface runs in a native window** using Microsoft Edge WebView2, hosted by the Python process. The two sides talk through an in-process bridge (commands in, events out). **There is no listening network port.** Interface files are bundled and loaded from disk.
3. **The window shell is chosen by a time-boxed spike** ([D-21](../brainstorm/open-questions.md#d-21)): pywebview or PyTauri. The spike's pass/fail tests are smooth token streaming, a DAX editor with autocomplete from the live model, zero listening ports, and a signed package that launches on a managed Windows machine without antivirus complaints. The result is recorded as its own ADR.
4. **Reuse what exists.** The POC's editor and model-map JavaScript move over. Monaco (the editor inside VS Code) is the base for the DAX editor. Off-the-shelf chat components that speak the AG-UI event protocol are evaluated in the spike ([D-22](../brainstorm/open-questions.md#d-22)).
5. **Streamlit is retired.** It may stay as a developer harness while the core is extracted, and is removed before the pilot.

## Consequences

**Easier**
- All five problems above go away: no port, no browser tab, a normal long-running process, a real frontend and a smaller package.
- The tested Python safety core and the official Claude library stay.
- The same build runs on laptops and on single-user cloud PCs ([ADR-0003](0003-deployment-tiers-and-file-storage.md)).
- The WebView2 Evergreen runtime is kept up to date automatically by Microsoft.

**Harder, and accepted**
- Two languages and two toolchains, Python and TypeScript.
- Frontend skills are needed, and the interface is rewritten apart from the editor and model map.

## Alternatives considered

| Option | Outcome | Why |
|---|---|---|
| Harden Streamlit | Rejected | Keeps the port and the browser tab; the interface ceiling stays. |
| Other Python web UI frameworks (Chainlit, NiceGUI native mode) | Rejected | Still a local web server behind the window. Chainlit has been volunteer-maintained since May 2025. |
| Flet (Python driving Flutter, in-process) | Rejected for now | No port and pure Python, but the DAX editor and model map would have to be rebuilt in Flutter instead of reused. |
| Tauri with a separate Python process | Fallback | Same interface and the strongest shell security model, but more moving parts. |
| Electron with a separate Python process | Rejected | Heavy, and we would own Chromium security patching. |
| .NET rewrite (WinUI or WPF with WebView2) | Fallback | Best fit for Windows, but throws away the tested Python core. |
| Open WebUI | Rejected | A self-hosted, multi-user chat website. It can't reach each user's local Power BI Desktop, our safety controls would become plugins in its codebase, it is chat-only, and its license requires keeping its branding. |
| Run inside existing AI hosts through MCP Apps (Claude Desktop, VS Code) | Not primary; possible later entry point | The host owns the endpoint and the transcript, which conflicts with ADR-0001 unless configured. MCP Apps give small widgets per tool call, not a workbench. |
| Tabular Editor 3's AI assistant (buy instead of build) | Rejected | Its interface doesn't fit our users' workflow, and it covers semantic models only. |

## How we will verify it

- **Release smoke test:** the app process opens no listening sockets.
- **Import rule:** core packages never import interface code, and the interface reaches the core only through bridge commands.
- **Review checklist:** no policy or approval logic in TypeScript.
- **Spike first:** results are recorded as an ADR before interface work starts.
