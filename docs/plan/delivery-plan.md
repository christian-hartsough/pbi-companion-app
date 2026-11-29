# Delivery plan: the native desktop app and the Strict tier

- **Status:** Draft v0.1
- **Implements:** [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) (Python core + TypeScript interface in a WebView2 window) · [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) (deployment tiers and file storage)
- **Decision log:** [decisions.md](../decisions.md)

## 1. Target architecture

One process per user. The Python core does everything that matters for safety; the window only displays it.

```mermaid
flowchart LR
  subgraph APP["PBI Companion: one process per user"]
    subgraph WIN["Native window (WebView2, via pywebview or PyTauri)"]
      UI["TypeScript interface<br/>chat and approvals, Workshop (Monaco),<br/>model map, Health, History"]
    end
    BRIDGE["In-process bridge<br/>commands in, events out<br/>no network port"]
    subgraph CORE["Python core"]
      AGENT["Agent loop"]
      GOV["Governance<br/>policy, guard, approvals,<br/>snapshots, audit"]
      EP["Endpoint client<br/>exactly one endpoint"]
      STORE[("Local stores")]
    end
  end
  MCP["Power BI Modeling MCP server<br/>(Microsoft, local child process)"]
  PBI["Power BI Desktop"]
  LLM["The one LLM endpoint"]

  UI <--> BRIDGE
  BRIDGE <--> AGENT
  AGENT --> GOV
  GOV --> MCP
  MCP --> PBI
  AGENT --> EP
  EP --> LLM
  GOV --> STORE
```

**Ground rules**
- **The core never imports interface code, and the interface holds no policy logic.** Every approval, refusal and write decision happens in Python.
- **The bridge carries two kinds of message.**
  - *Commands* from the interface, for example: send message, approve change, reject change, apply draft, undo, set mode, plug in endpoint.
  - *Events* from the core, for example: text deltas, proposed changes awaiting approval, state changes, errors.
  - Events follow the AG-UI shape where it fits, so off-the-shelf chat components can consume them ([D-22](../brainstorm/open-questions.md#d-22)).
- **No listening port.** Interface files are bundled and loaded from disk, and a release smoke test checks that the process opens no listening sockets.
- **The endpoint client implements the existing contract:** the [endpoint spec](../architecture/llm-endpoint.md) and the schemas in [`config/`](../../config/).

## 2. Native desktop app phases

| Phase | Goal | Main work | Done when |
|---|---|---|---|
| **0. Close blockers** | Settle what shapes the core | [D-01](../brainstorm/open-questions.md#d-01) decided: Claude now, ChatGPT version later ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)). [D-05](../brainstorm/open-questions.md#d-05) decided: Pydantic AI on the official Claude SDK ([ADR-0005](../adr/0005-model-layer-pydantic-ai.md), 2026-11-28) | Done: D-05 recorded as an ADR |
| **1. Spike** (2-day time box) | Pick the window shell and chat building blocks | Build the thin slice in pywebview first; PyTauri only for a test pywebview fails (decision log row 35). Result: pywebview passed all four tests (row 39). Try assistant-ui and CopilotKit against it (tests below) | Shell and chat approach recorded as an ADR; packaging question [D-11](../brainstorm/open-questions.md#d-11) answered |
| **2. Core** (started 2026-11-29: governance, the Claude adapter, Microsoft's server policy and launch, the session, profile load, secrets, preflight and instructions are built, see [`core/`](../../core/README.md); T-29 to T-30 still open) | A headless Python core | The internal model interface ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)) with the Claude adapter and a fake provider for tests; endpoint client with preflight and failure classes; the governance package promoted from the limit-test spike; MCP session; local stores; the command and event API; tests with no UI | A scripted session runs end to end with no window: propose → approve → write → undo, with paired audit events |
| **3. Interface MVP** | The pilot-critical screens | Chat with approval cards (a delete lists what it will indirectly break and what goes with it, decision log rows 31 and 32; a risky change asks once more, which a setting can skip, row 37), the endpoint card, **Settings > Endpoint** (plug-in flow), Workshop Focus with the Monaco DAX editor | A real Desktop model can be edited through approved changes |
| **4. Interface parity** | The rest of the v1 feature list | Rolodex and Compare, History and Undo, the model map, Health, the Relationship builder, Report Studio | Every feature tagged v1 in the feature list is present |
| **5. Hardening (Standard tier)** | Enterprise-ready on laptops | Machine policy layer (tighten-only); signed, packaged build, launched on a company-managed machine; bundled and pinned MCP runtime; Event Log channel; egress tiers and the Full Model Access split ([D-07](../brainstorm/open-questions.md#d-07)); first-run notice; no-port smoke test; synced-folder warning for PBIP projects | Every **[Planned]** v1 item in the brief is closed or explicitly deferred |
| **6. Pilot** | Prove it with real users | 5 to 10 BI developers, DEV files, Tier 1 egress, Standard mode | Exit criteria in [brief §17](../enterprise/enterprise-readiness-brief.md#17-rollout-path) |

**Spike pass/fail tests (phase 1)**
1. Streams agent text smoothly while the interface stays responsive.
2. Hosts the Monaco editor with DAX autocomplete fed from the live model.
3. Opens **no** listening port. Check with `netstat`, and remember that pywebview starts its own file server if pages are loaded from relative paths.
4. Builds a package that launches without antivirus complaints. In the spike, it's unsigned on a personal PC with a Defender scan. Signing and a launch on a company-managed machine move to phase 5 (decision log row 34).

If both shells fail test 3 or 4, fall back to Tauri with a separate Python process, or to .NET (see the [ADR-0002 alternatives](../adr/0002-ui-architecture-python-core-webview2.md#alternatives-considered)).

## 3. Future tier: Strict (managed cloud PC)

The same app, deployed where users can't tamper with it. It goes on the roadmap after the Standard-tier pilot.

**What IT provides**

| Area | Requirement |
|---|---|
| Machine | One per user: a Windows 365 Cloud PC, or a personal Azure Virtual Desktop host pool. Never a pooled, multi-session host. |
| Image | Power BI Desktop (pinned version), PBI Companion (signed), a git client, the Event Log forwarding agent, and the machine policy file. Users are not local administrators. |
| Network | Outbound access only to the LLM endpoint (a private connection if the provider offers one), the identity provider, the git host, and the Microsoft services Power BI Desktop needs. |
| Data | Clipboard and drive sharing back to the user's own device off (or one-way in). Local stores live on the managed disk under the retention policy. |
| Files | PBIP projects cloned from git. Finished .pbix files on SharePoint. No OneDrive sync of PBIP folders. |
| Policy | The Strict preset: managed endpoint locked, egress Tier 1, no auto-approve, production path patterns set. |

**What the app adds for this tier** [Planned]
- A startup check that refuses to run on a multi-session host (detection method to verify).
- A **Strict** policy preset.
- The host type (laptop or cloud PC) recorded in the audit log.

**Checklist before offering the tier**
- [ ] Desktop and the app perform acceptably at the chosen cloud PC size. Memory sizing comes from pilot data.
- [ ] `netstat` shows no listening ports opened by the app.
- [ ] From inside the image, only the allowed hosts are reachable.
- [ ] Clipboard and drive sharing are blocked as configured.
- [ ] Kill-switch drill: revoke the endpoint, then confirm AI features pause and local features keep working.
- [ ] The brief gains per-user sizing and cost for the tier.

## 4. Later, not planned yet

- **Pull-request mode** ([D-20](../brainstorm/open-questions.md#d-20)): for teams on PBIP and git, a server-side agent proposes changes as pull requests, people review the diffs, and Fabric's git integration deploys to a dev workspace for validation.
- **MCP Apps entry point:** expose the governed tools inside Claude Desktop or VS Code for power users, without replacing the app.
- **ChatGPT version:** an OpenAI and Azure OpenAI adapter behind the same model interface, offered only after its own validation ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)).

## 5. Risks to the plan

| Risk | Mitigation |
|---|---|
| Both Python shells fail the spike | Fall back to Tauri with a separate Python process, or to .NET (ADR-0002). |
| Frontend skills gap | Off-the-shelf chat components, Monaco, and a deliberately thin interface. |
| Microsoft's Power BI Modeling MCP server changes while in preview | Pin versions, isolate it behind an adapter, and keep contract tests. |
| Power BI Desktop memory use on cloud PCs | Size from pilot data before offering the Strict tier. |
| Teams resist moving PBIP projects to git | Start with teams already on git; the app warns about synced folders. |
