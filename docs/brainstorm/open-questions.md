# Open questions

The decision backlog. Each item lists options, a recommendation and a status. When an item is decided it becomes an ADR and the row links to it.

**Status values.** **Open**: needs a call. **Proposed**: the recommendation stands unless someone objects. **Research**: needs a spike first. **Decided**: see the linked ADR.

| ID | Question | Recommendation | Status |
|---|---|---|---|
| [D-01](#d-01) | Which endpoints can be plugged in: Claude on any host, or any LLM? | Claude on any host for v1 | Open |
| [D-02](#d-02) | Allow same-endpoint model fallback when the model refuses? | No, keep it off | Open |
| [D-03](#d-03) | Product and agent names | Decide before the first build | Open |
| [D-04](#d-04) | UI shell: keep Streamlit or move to a desktop shell? | Spike Streamlit hardening first | Open |
| [D-05](#d-05) | Agent framework: official Anthropic SDK or LangChain? | Official SDK | Open |
| [D-06](#d-06) | Machine policy delivery: ProgramData JSON, registry/ADMX, or both? | JSON first | Proposed |
| [D-07](#d-07) | Split Full Model Access into local preview and data egress? | Yes | Proposed |
| [D-08](#d-08) | Treat Studio page screenshots as data (Tier 2)? | Yes | Proposed |
| [D-09](#d-09) | Encrypt transcripts at rest, or rely on BitLocker? | Needs IT input | Open |
| [D-10](#d-10) | Default audit redaction level | Metadata only | Proposed |
| [D-11](#d-11) | Packaging: MSIX, MSI or Intune Win32? | Follows D-04 | Open |
| [D-12](#d-12) | Respect Purview sensitivity labels? | Spike feasibility | Research |
| [D-13](#d-13) | Keyless auth to the Claude API through workload identity federation? | Spike feasibility | Research |
| [D-14](#d-14) | Limit v1 to Power BI Desktop models (no Service or Fabric XMLA)? | Yes | Proposed |
| [D-15](#d-15) | Support multi-session hosts (AVD, Citrix, RDS) in v1? | Not until the UI channel is hardened | Open |
| [D-16](#d-16) | Saved endpoint profiles for quick switching? | No, one slot | Decided: [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) |
| [D-17](#d-17) | Which model the host presets suggest | `claude-opus-5-5` | Proposed |

## Details

<a id="d-01"></a>
### D-01: Which endpoints can be plugged in?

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

- **Keep Streamlit.** The fastest path to parity with the POC. Needs loopback binding plus a per-launch secret to meet brief §7.3.
- **Desktop shell (WebView2-based).** No listening socket, native packaging, a better fit for Intune. Costs a UI rewrite.
- **Recommendation:** a short spike on Streamlit hardening. If a per-launch secret cannot be enforced on the websocket, move to a desktop shell.

<a id="d-05"></a>
### D-05: Agent framework

The POC uses LangChain. The official Anthropic SDK has a client for every host in D-01 option A with the same Messages interface, and exposes prompt caching, streaming tool input, refusal stop reasons and token counting directly. **Recommendation:** the official SDK. A smaller SBOM and fewer abstraction layers between the governance code and the wire.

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

MSIX (clean install and uninstall, per-user, modern) versus MSI (familiar to Configuration Manager) versus an Intune Win32 app wrapping an installer. Depends on D-04 and on the target organization's tooling.

<a id="d-12"></a>
### D-12: Sensitivity labels

Can the app reliably read the Purview label on a `.pbix` file, and on a `.pbip` project? If so, map labels to caps, for example *Highly Confidential* means Tier 1 at most, or AI off.

<a id="d-13"></a>
### D-13: Keyless first-party auth

The Claude API supports workload identity federation: exchange an identity token for short-lived access. Spike: can a desktop app use the user's Entra ID token with a federation rule, and is that a supported pattern? If not, enterprise profiles use Foundry, Bedrock, Vertex, the Anthropic-operated cloud hosts, or a gateway.

<a id="d-14"></a>
### D-14: Desktop-only scope for v1

Yes. Remote XMLA connections to Service and Fabric models are blocked by guard policy, and reopening that is a separate review.

<a id="d-15"></a>
### D-15: Multi-session hosts

Not supported until the UI channel is same-user only (brief §7.3).

<a id="d-16"></a>
### D-16: Saved endpoint profiles

Decided by ADR-0001: one slot, and plugging in a new endpoint replaces it. Might return for developer builds only.

<a id="d-17"></a>
### D-17: Preset model

Presets suggest `claude-opus-5-5`. The profile always names its model explicitly, and enterprise policy can restrict the list (`allowed_models`).

## Idea parking lot

Not decisions yet. Things worth keeping.

- **Register as a Power BI Desktop External Tool.** Desktop passes the local server and database to external tools at launch, which could make "which model am I connected to?" exact and give users a one-click entry point from the ribbon.
- **Accept `Measure Name = expression` pastes.** The Workshop flags a leading `=` as an error. When a paste starts with `Name =`, split it into name and expression instead of complaining.
- **Change sets.** Group the writes from one approval so they apply and roll back together.
- **Egress journal.** A per-session view of what left the device: classes, sizes, endpoint, model.
- **Endpoint files.** Double-click import for `*.endpoint.json`; IT publishes one per approved endpoint.
- **"Explain this session" export.** A reviewer-friendly summary of a session: what was sent, what changed, who approved it.
