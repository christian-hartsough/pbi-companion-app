# Open questions

The decision backlog. Each item lists options, a recommendation and a status. When an item is decided it becomes an ADR and the row links to it. Every decision so far is summarized in one table in the [decision log](../decisions.md).

**Status values.** **Open**: needs a call. **Proposed**: the recommendation stands unless someone objects. **Research**: needs a spike first. **Decided**: see the linked ADR.

| ID | Question | Recommendation | Status |
|---|---|---|---|
| [D-01](#d-01) | Which endpoints can be plugged in: Claude on any host, or any LLM? | Claude now; ChatGPT version later | Decided: [ADR-0004](../adr/0004-claude-first-chatgpt-later.md) |
| [D-02](#d-02) | Allow same-endpoint model fallback when the model refuses? | No, keep it off | Open |
| [D-03](#d-03) | Product and agent names | Decide before the first build | Open |
| [D-04](#d-04) | UI shell: keep Streamlit or move to a desktop shell? | A native desktop app: Python core + TypeScript interface in a WebView2 window | Decided: [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) |
| [D-05](#d-05) | How does the app talk to the model: official SDKs with our own loop, or Pydantic AI on top of them? | Pydantic AI on the official SDKs: every check passed (2026-11-28) | Decided: [ADR-0005](../adr/0005-model-layer-pydantic-ai.md) |
| [D-06](#d-06) | Machine policy delivery: ProgramData JSON, registry/ADMX, or both? | JSON first | Proposed |
| [D-07](#d-07) | Split Full Model Access into local preview and data egress? | Yes | Proposed |
| [D-08](#d-08) | Treat Studio page screenshots as data (Tier 2)? | Yes | Proposed |
| [D-09](#d-09) | Encrypt transcripts at rest, or rely on BitLocker? | Needs IT input | Open |
| [D-10](#d-10) | Default audit redaction level | Metadata only | Proposed |
| [D-11](#d-11) | Packaging: MSIX, MSI or Intune Win32? | Answered by the shell spike (D-21) | Open |
| [D-12](#d-12) | Respect Purview sensitivity labels? | Spike feasibility | Research |
| [D-13](#d-13) | Keyless auth to the Claude API through workload identity federation? | Spike feasibility | Research |
| [D-14](#d-14) | Limit v1 to Power BI Desktop models (no Service or Fabric XMLA)? | Yes | Decided: [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) |
| [D-15](#d-15) | Support multi-session hosts (AVD, Citrix, RDS)? | No: one user per machine, in every tier | Decided: [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) |
| [D-16](#d-16) | Saved endpoint profiles for quick switching? | No, one slot | Decided: [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) |
| [D-17](#d-17) | Which model the host presets suggest | `claude-opus-5-5` | Proposed |
| [D-18](#d-18) | Adopt Tabular Editor 3's AI assistant instead of building? | No | Decided: [decision log](../decisions.md) |
| [D-19](#d-19) | Build on Open WebUI? | No | Decided: [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) |
| [D-20](#d-20) | A remote service that edits cloud-stored files or published models? | Not in v1; revisit as a git pull-request mode | Decided for v1: [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) |
| [D-21](#d-21) | Window shell: pywebview or PyTauri? | pywebview | Decided: decision log row 39 |
| [D-22](#d-22) | Chat building blocks: assistant-ui, CopilotKit (AG-UI) or custom? | Our own page: same checks and speed, 2 packages against 155 | Recommended, waiting for your call: [ADR-0006](../adr/0006-window-shell-and-chat-page.md) (proposed) |
| [D-23](#d-23) | Where do PBIP projects in progress live? | Git; SharePoint/OneDrive for finished .pbix only | Decided: [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) |
| [D-24](#d-24) | Microsoft's MCP server may send usage data to Microsoft: accept it, or block its outbound traffic? | None yet (R-14): workboard T-17 gathers the facts | Research |
| [D-25](#d-25) | Should high-risk approvals also need a native Windows confirmation, which page script can't click? | An extra confirmation inside the app, which a setting can turn off | Decided: decision log row 37 |

## Details

<a id="d-01"></a>
### D-01: Which endpoints can be plugged in?

**Decided 2026-11-27** ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)): Claude on any host for v1. A ChatGPT version (OpenAI's GPT models through OpenAI or Azure OpenAI) comes later as another endpoint type, never as a fallback. The options below are kept for the record.

- **A. Claude on any host (recommended).** The Claude API, Claude Platform on AWS, Claude on Google Cloud, Bedrock, Vertex, Foundry, or a gateway that speaks the Anthropic Messages API. One protocol and one behavior to validate, with prompt caching, tool use and refusal handling available on every host.
- **B. Any LLM.** Add an OpenAI-compatible adapter (Azure OpenAI, OpenAI, local models). Broadest reach, but it doubles the evaluation and governance test matrix, and features drop to the common denominator.
- **C. Gateway-only for enterprise.** Enterprise profiles must point at an organization gateway; personal profiles stay direct. Combines with A or B.
- The schema already has one place for this switch: `connection.protocol` on the `gateway` provider. Choosing B adds a value there, not a redesign.

<a id="d-02"></a>
### D-02: Same-endpoint model fallback on refusal?

The Claude API, and the Anthropic-operated cloud hosts, can reroute a refused request to another Claude model on the server side. The endpoint and processor stay the same; the model changes.

- **Off (recommended for v1).** Matches ADR-0001's "model sent verbatim". Keeps per-model approvals and the audit trail simple, and behaves the same on every host, since Bedrock, Vertex and Foundry do not offer it.
- **On, behind policy.** Fewer dead ends if refusals show up on legitimate modeling work.
- Revisit with evidence: count refusals during the pilot.

<a id="d-03"></a>
### D-03: Names

The POC is *Reaper*, with an agent called *Jack* and scythe artwork. This repo is *pbi-companion-app*. A tool named Reaper may have a harder time at a change advisory board than its controls deserve. Options: keep Reaper and Jack; PBI Companion with Jack; something new.

<a id="d-04"></a>
### D-04: UI shell

**Decided 2026-11-27: a native desktop app** ([ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md)), called "Option B" during the discussion. A Python core plus a TypeScript interface in a native WebView2 window, with no listening port. Streamlit is retired from the product. Why: Streamlit is a local web server in a browser tab, its rerun model fights a streaming agent, the hardest interface pieces already bypass it, and it is heavy to package. The window shell itself is [D-21](#d-21).

<a id="d-05"></a>
### D-05: How the app talks to the model

This layer sits between our safety code and the model: every tool call the model makes passes through it. With a ChatGPT version planned ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)), it also decides how hard adding a second provider will be.

**What matters, most important first**

| # | Factor | Why it matters here |
|---|---|---|
| 1 | Control of the tool loop | Approval, guard and snapshot must run before every write, in our code, and a truncated or invalid tool call must never execute. Whoever runs the loop owns those guarantees. |
| 2 | No hidden retries or fallbacks | ADR-0001 allows only bounded retries to the same endpoint and model. Frameworks can add their own; LangChain has a built-in `with_fallbacks`. |
| 3 | Claude-specific features | Prompt caching (the app's cost savings), effort and thinking, the refusal stop reason, token counting (our preflight) and streamed tool input. Each wrapper layer can lag behind or hide these. |
| 4 | Error detail | Our failure classes need the HTTP status, `retry-after` and stop reasons, not a wrapped generic error. |
| 5 | Every Claude host | Claude API, Foundry, Bedrock, Vertex, Claude Platform on AWS, Claude on Google Cloud, gateways. |
| 6 | ChatGPT version later | A second provider must fit without touching governance code. |
| 7 | Audit and debugging | Exact requests and responses for audit records and support. Fewer layers make this easier. |
| 8 | Dependencies and churn | Every package goes into the security review (SBOM) and needs updating. The POC already groups its LangChain updates in Dependabot ([inventory §25](../feature-inventory.md#25-developer--build--ci-features)). |
| 9 | Porting the POC | The POC uses LangChain, but most of its value (guard, approvals, snapshots) is our own code either way. |

**The options against those factors:** see [Official SDKs vs. Pydantic AI](../architecture/model-layer-sdks-vs-pydantic-ai.md), researched 2026-11-27. Pydantic AI runs on top of the same official Claude clients, so the choice is about who runs the agent loop and what comes built in. LangChain is off the shortlist: it puts the most layers between our safety code and the model, and adds nothing the other two lack.

**Ruled out:**
- **The Claude Agent SDK:** Claude Code as a library. It brings its own file and shell tools, and it is Claude-only.
- **Managed Agents:** Anthropic hosts the loop and a cloud sandbox, but our tools must run on the user's machine next to Power BI Desktop.
- **Anthropic's built-in tool-runner helper:** Claude-only, so it doesn't fit a loop that must also serve the ChatGPT version.

**Decided 2026-11-28: [ADR-0005](../adr/0005-model-layer-pydantic-ai.md), Pydantic AI on the official Claude SDK.** Every check passed: limits (offline and live), Microsoft's real server, packaging, token cost and licenses. Rather than building both routes, we stress-tested Pydantic AI against our deepest controls: [limit tests](../../spikes/pydantic-ai-limits/README.md). Offline, **46 of 46 pass and no wall was found**. Two library defaults needed one small hook each. Under rule R-14 the decision becomes final only after the remaining checks: the live tier against the real Claude API (T-14), and Microsoft's real MCP server plus a packaged Windows build (T-15). An earlier version of this entry recommended the SDK route while half of Pydantic AI's column was still unverified ([PH-09](../../WORKBOARD.md#4-potholes)).

Sources, checked 2026-11-27: [LangChain Anthropic integration](https://docs.langchain.com/oss/python/integrations/chat/anthropic), [LangChain prompt caching middleware](https://reference.langchain.com/python/langchain-anthropic/middleware/prompt_caching), [Pydantic AI deferred tools](https://ai.pydantic.dev/deferred-tools).

<a id="d-06"></a>
### D-06: Machine policy delivery

`%ProgramData%\PBICompanion\policy\*.json` first: admin-writable, deployable with Intune, easy to review in a diff. Add an ADMX template if Group Policy shops ask. Policy-path environment variables become developer-only.

<a id="d-07"></a>
### D-07: Split Full Model Access

Local preview (DAX queries whose results only the user sees) versus data egress (the agent reads query results). See brief §4.3.

<a id="d-08"></a>
### D-08: Screenshots are data

Rendered pages show values. Proposal: Studio's screenshot review loop requires Tier 2. Reference images the user attaches stay Tier 1, with a clear note that they are sent.

<a id="d-09"></a>
### D-09: Transcripts at rest

- Encrypt the SQLite database, or its sensitive columns, with DPAPI.
- Rely on BitLocker and user-profile permissions, and enforce retention instead.
- Either way: a retention period in days, and a "do not keep transcripts" policy.

<a id="d-10"></a>
### D-10: Default audit redaction

`metadata` by default: object names, operations, sizes. `full` (DAX bodies, payloads) is opt-in per policy, for investigations.

<a id="d-11"></a>
### D-11: Packaging

MSIX (clean install and uninstall, per-user, modern) versus MSI (familiar to Configuration Manager) versus an Intune Win32 app wrapping an installer. Depends on the shell chosen in [D-21](#d-21) and on the target organization's tooling.

<a id="d-12"></a>
### D-12: Sensitivity labels

Can the app reliably read the Purview label on a `.pbix` file, and on a `.pbip` project? If so, map labels to caps, for example *Highly Confidential* means Tier 1 at most, or AI off.

<a id="d-13"></a>
### D-13: Keyless first-party auth

The Claude API supports workload identity federation: exchange an identity token for short-lived access. Spike: can a desktop app use the user's Entra ID token with a federation rule, and is that a supported pattern? If not, enterprise profiles use Foundry, Bedrock, Vertex, the Anthropic-operated cloud hosts, or a gateway.

<a id="d-14"></a>
### D-14: Desktop-only scope for v1

**Decided 2026-11-27** ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)). Yes. Remote XMLA connections to Service and Fabric models are blocked by guard policy, and reopening that is a separate review. Editing published models over XMLA needs read-write capacity settings, blocks downloading the model as .pbix afterwards, and lands on what is often production.

<a id="d-15"></a>
### D-15: Multi-session hosts

**Decided 2026-11-27** ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)). Not supported in any tier: one user per machine. Microsoft community staff say Power BI Desktop isn't designed for several users on one host, and shared hosts share the local network that Desktop's model engine listens on. The app will detect a multi-session host and refuse to start [Planned].

<a id="d-16"></a>
### D-16: Saved endpoint profiles

Decided by ADR-0001: one slot, and plugging in a new endpoint replaces it. Might return for developer builds only.

<a id="d-17"></a>
### D-17: Preset model

Presets suggest `claude-opus-5-5`. The profile always names its model explicitly, and enterprise policy can restrict the list (`allowed_models`).

<a id="d-18"></a>
### D-18: Tabular Editor 3's AI assistant

**Decided 2026-11-27: not adopting it.** It overlaps with much of the model-side feature set: bring-your-own key, separate permissions for model metadata and model data, reviewable and undoable changes, enterprise policies and an audit log. But its interface doesn't fit our users' workflow, and it covers semantic models only, while our scope includes report authoring (Studio).

<a id="d-19"></a>
### D-19: Open WebUI

**Decided 2026-11-27: not building on it** ([ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md)). Open WebUI is a self-hosted, multi-user chat website that runs on a server. It can't reach each user's local Power BI Desktop, our approval gate, snapshots and undo would become plugins in its codebase, it is chat-only rather than a workbench, and its license requires keeping its branding unless you buy an enterprise license. Full comparison and interim guidance for people using it today: [Open WebUI vs. the native desktop app](../architecture/open-webui-vs-native-desktop-app.md).

<a id="d-20"></a>
### D-20: Remote editing service

**Decided for v1 2026-11-27: no** ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)). .pbix files can't be edited on a server. PBIP edits there lose the live engine. Published-model edits hit production and need capacity. One service holding everyone's access concentrates the damage if it is breached.

**Revisit later as a pull-request mode:** for teams on PBIP and git, a server-side agent proposes changes as pull requests, people review the diffs, and Fabric's git integration deploys to a dev workspace for validation.

<a id="d-21"></a>
### D-21: Window shell

**pywebview** (mature, pure Python, WebView2 on Windows) versus **PyTauri** (Python embedded in a Tauri app with its capability-based security model; younger project). Decided by the two-day spike in the [delivery plan](../plan/delivery-plan.md#2-native-desktop-app-phases). It must pass four tests: smooth streaming, Monaco with live-model DAX autocomplete, no listening port, and a signed package that launches cleanly on a managed machine.

**Spike order: pywebview first, PyTauri only if pywebview fails a test** (decision log row 35). [Spike](../../spikes/window-shell/README.md).

**Decided 2026-11-28: pywebview** (decision log row 39). It passed all four tests on Windows, so PyTauri wasn't tested (row 35). Signing and a managed machine wait for phase 5 (decision log row 34).

**Project health, checked 2026-11-28 (PyPI):**
- pywebview's latest release is 6.2.1, from 2026-04-15. It reaches WebView2 on Windows through pythonnet (3.2.1, 2026-10-08).
- PyTauri's latest release is 0.8.0, from 2025-09-01: fourteen months with no release. Its prebuilt `pytauri-wheel` includes Python 3.13 wheels for Windows, so no Rust toolchain is needed.

<a id="d-22"></a>
### D-22: Chat building blocks

Evaluate **assistant-ui** (a React chat runtime with an AG-UI adapter) and **CopilotKit** (a fuller stack with human-in-the-loop approval patterns) against a thin custom component. Both speak AG-UI, an open event protocol between agents and interfaces. Pick whatever renders our approval cards with the least code and the smallest dependency footprint.

**A constraint from step 2** (decision log row 38): the component must take AG-UI events that the core pushes in through the window's bridge. It can't open its own HTTP connection to a backend, and with no local web server there would be nothing to connect to (ADR-0002).

**Where it stands (2026-11-29):** both libraries can drive an AG-UI agent that runs in the page, so both fit the constraint. CopilotKit was set aside on footprint: 685 npm packages and a 17.9 MB script for a minimal chat, against assistant-ui's 111 and 1.4 MB. assistant-ui and our own page are built and measured in [step 4](../../spikes/window-shell/README.md#what-step-4-checks-and-how).

**First Windows run (2026-11-29):** both pages passed every automatic run, normal and strict, and our page passed its hands-on run. assistant-ui's hands-on run recorded nothing, so how it feels in use is still unmeasured. Since then, both pages show raw HTML in replies as text (decision log row 42).

**The rerun (2026-11-29): both pages passed every check**, the hands-on runs included.

**Recommendation: our own page** ([ADR-0006](../adr/0006-window-shell-and-chat-page.md), proposed). The variables, as measured on Windows:

| Variable | assistant-ui | Our own page |
|---|---|---|
| Must-haves: pushed events, approval cards, the hostile line, the strict page policy, no port | Pass | Pass |
| Speed: frames, delivery, bridge, your input | The same | The same |
| Code of its own | 144 lines | 152 lines |
| Script, and npm packages inside it | 1.5 MB, 155 | 89 KB, 2 |
| Versions in the chat path | 0.15.36, and its AG-UI adapter 0.1.10 | marked 18.2.0, DOMPurify 3.4.18 |
| Blocked reports beyond our controls | 1, from zod | None |

- **This question's rule** picks the least code and the smallest footprint. The code is a tie. Our page's script is about 17 times smaller, with 2 packages instead of 155.
- **Not vetted: accessibility.** It can't change the pick: the approval card is our own component on either page, and our page's markup is entirely ours. It gets checked on the page we keep (workboard T-26).
- **Not measurable: how each page felt to you.** If assistant-ui felt better in use, that weighs against the footprint.

<a id="d-23"></a>
### D-23: Where PBIP projects live

**Decided 2026-11-27** ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)). PBIP projects in progress live in git (Azure DevOps or GitHub). Finished .pbix files may live in SharePoint or OneDrive. Why: OneDrive locks files while it syncs, which breaks PBIP saves; multi-file projects can open half-synced; there's no way to merge two people's edits; and our undo assumes the app is the only writer.

<a id="d-24"></a>
### D-24: Usage data from Microsoft's MCP server

Microsoft's README for the Power BI Modeling MCP server says: "The software may collect information about you and your use of the software and send it to Microsoft." It documents no off switch (read 2026-11-27). There are two choices:
- **Accept it** under Microsoft's privacy statement, as the organization does for other Microsoft software.
- **Block it.** Block the server's outbound traffic except to localhost. v1 might tolerate that, because it only talks to the local Desktop engine.

What's unknown, and gathered by workboard T-17: what it sends and where, whether it still works when blocked, and whether Microsoft offers an opt-out. No recommendation until then (R-14).

<a id="d-25"></a>
### D-25: A native confirmation for high-risk approvals

**Decided 2026-11-28** (decision log row 37). Risky changes get an extra confirmation inside the app, after the approval card, and a setting can turn it off if it becomes redundant. The approval card itself always stays. Which operations count as risky is workboard T-23. Script injected into the page is kept out by the page's own defenses: text-only model output, the fingerprint check, a ledger the page can't reach, and the strict page policy if the step 2 run shows the bridge works under it. The question as it was asked:

The approval card lives in the web page. If the page ever ran injected script, that script could press Approve; a bug in a future Markdown renderer is one way in. Today's checks make that hard:
- model text is shown only as text;
- an approval must name the waiting change and carry the fingerprint its card showed;
- the page can't reach the approval ledger (decision log row 36).

The options:
- **The page only.** The card stays the only confirmation, behind a strict Content-Security-Policy.
- **Native for high-risk changes.** Deletes, bulk changes, or anything on a production model also open a Windows dialog, which page script can't click. pywebview has one: `create_confirmation_dialog` (version 6.2.1, read 2026-11-28).
- **Native for every change.** The safest, and the slowest to use.

What's unknown:
- whether WebView2 keeps pywebview's bridge working under a strict policy (T-04 step 2's strict run);
- which operations count as high-risk (the [operation classes](../architecture/mcp-tool-surface.md#3-operation-classes-draft)).

No recommendation until then (R-14).

## Idea parking lot

Not decisions yet. Things worth keeping.

- **Register as a Power BI Desktop External Tool.** Desktop passes the local server and database to external tools at launch, which could make "which model am I connected to?" exact and give users a one-click entry point from the ribbon.
- **Accept `Measure Name = expression` pastes.** The Workshop flags a leading `=` as an error. When a paste starts with `Name =`, split it into name and expression instead of complaining.
- **Change sets.** Group the writes from one approval so they apply and roll back together.
- **Egress journal.** A per-session view of what left the device: classes, sizes, endpoint, model.
- **Endpoint files.** Double-click import for `*.endpoint.json`; IT publishes one per approved endpoint.
- **"Explain this session" export.** A reviewer-friendly summary of a session: what was sent, what changed, who approved it.
- **Synced-folder warning.** When an open PBIP project sits in a OneDrive or SharePoint sync folder, warn the user and point to git.
- **MCP Apps entry point.** Expose the governed tools inside Claude Desktop or VS Code for power users, alongside the app rather than instead of it.
