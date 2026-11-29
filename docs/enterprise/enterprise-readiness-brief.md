# PBI Companion: Enterprise Readiness Brief

| | |
|---|---|
| **Status** | Draft v0.1, brainstorm. Not yet reviewed. |
| **Audience** | Information security · IT and endpoint engineering · data governance and privacy · legal and procurement · BI platform owners (CoE) · AI governance |
| **Last updated** | 2026-11-26 |
| **Related** | [Decision log](../decisions.md) · [Feature inventory](../feature-inventory.md) · [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) · [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) · [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) · [LLM endpoint spec](../architecture/llm-endpoint.md) · [Delivery plan](../plan/delivery-plan.md) · [Open questions](../brainstorm/open-questions.md) |

**Tags used below.** **[POC]** exists in the proof of concept, per the feature inventory. **[Planned]** proposed in this brief and not built yet. **[Open]** needs a decision, linked to the backlog.

---

## 1. Summary for reviewers

PBI Companion is a Windows desktop app for people who build Power BI semantic models and reports. An AI agent reads the model open in Power BI Desktop and proposes changes: DAX measures, calculated columns, relationships, descriptions, report pages. The user approves each change. Microsoft's Power BI Modeling MCP server applies approved changes to the local model. Every agent tool call passes one governed choke point: allowlist, policy check, approval, snapshot, audit.

| Question | Short answer | See |
|---|---|---|
| What does it connect to? | The Power BI Desktop model on the user's own machine, and exactly one LLM endpoint chosen by the user or the organization. | §3, §5 |
| What leaves the device? | By default, model metadata (object names, DAX, descriptions, relationships) and the user's messages. Query results and rendered visuals leave only if policy allows Tier 2. | §4 |
| Can we choose where it goes? | Yes. IT can pin one endpoint, for example Claude in the organization's Microsoft Foundry tenant or the organization's LLM gateway. There is no fallback endpoint. | §5 |
| Does it phone home? | Our own code doesn't: no telemetry, analytics, crash reporting or update checks. But two Microsoft components do something. Microsoft's Power BI Modeling MCP server, which the app runs, says it may send usage data to Microsoft, and it documents no off switch ([D-24](../brainstorm/open-questions.md#d-24)). WebView2, which draws the app's window, made its own HTTPS connections in every spike run (workboard T-24). | §7.1 |
| Can it change production models? | v1 works on local Desktop files only. Remote Service and Fabric connections are blocked, and files matching production patterns open read-only. | §2, §8.4 |
| Who approves changes? | The user, per change, enforced in code. Admins can force read-only or forbid auto-approve. | §8 |
| Can users bypass policy? | Not through the app: machine policy wins and merges only tighten. A local administrator can tamper with any desktop app, so the hard controls sit at the endpoint. The Strict tier also runs the app on managed cloud PCs where users are not administrators. | §3.2, §17.1 |
| What is stored locally? | Chat transcripts, audit and action logs, rollback snapshots, settings. Keys go in the Windows credential store. Retention is configurable. | §10 |
| How do we turn it off? | Revoke the endpoint route or credential (immediate, organization-wide), or push a policy that disables AI features. | §8.5 |
| What risk remains? | Prompt injection through model content, the sensitivity of metadata itself, and client-side controls on machines where users are local admins. | §15 |

## 2. Scope and intended use

**In scope for v1**
- Authoring and reviewing semantic models in Power BI Desktop (`.pbix`, `.pbip`) on the user's own device. Windows 11; Windows 10 only where the organization still has Extended Security Updates, since it left mainstream support in October 2025.
- Report authoring into PBIR (`.pbip`) projects through Report Studio.
- Local model health checks, documentation and exports.
- Two deployment tiers from one build: **Standard** on the user's managed device, and **Strict** on a managed single-user cloud PC (future; §17.1).

**Out of scope for v1**
- Models in the Power BI Service or Fabric workspaces (XMLA endpoints). Changing shared production models is a different risk profile and deserves its own review. Decided in [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md); enforced by guard policy [Planned].
- Server-side editing of files stored in OneDrive or SharePoint ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)).
- Data refresh, data source credentials, on-premises gateways, deployment pipelines.
- Unattended or scheduled runs. A person is present for every session.
- Shared multi-session hosts (pooled Azure Virtual Desktop, Citrix, Remote Desktop servers). One user per machine: Microsoft community staff say Power BI Desktop isn't designed for several users on one host. Decided in [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md).

**Where files live.** PBIP projects in progress live in git (Azure DevOps or GitHub). SharePoint and OneDrive are for finished .pbix files only, because sync locks and half-synced folders break PBIP projects ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)).

**Intended users.** BI developers and analysts who already have Power BI Desktop and edit rights to the files they open. The app sees exactly what the user's Desktop session sees. It adds no data access.

**Not intended for** decisions about individuals, or as a source of truth for reported figures. Agent output is a proposal that a person reviews.

## 3. Architecture and trust boundaries

```mermaid
flowchart LR
  subgraph DEVICE["User's Windows device (user session)"]
    UI["Companion UI"]
    CORE["Companion core<br/>agent loop, policy engine,<br/>runtime guard, audit"]
    MCP["Power BI Modeling MCP server<br/>(Microsoft, local process)"]
    PBI["Power BI Desktop<br/>local Analysis Services instance"]
    BRIDGE["Desktop bridge<br/>file identity, reload, screenshots"]
    STORE[("Local store<br/>transcripts, logs, snapshots")]
    CRED[("Windows credential store")]
    POLICY[("Machine policy<br/>admin-writable folder")]
  end
  GW["Organization LLM gateway (optional)<br/>identity, DLP, quotas, logging"]
  LLM["The one LLM endpoint<br/>Claude on Foundry, Bedrock, Vertex,<br/>AWS, Google Cloud or the Claude API"]

  UI <--> CORE
  CORE <--> MCP
  MCP <--> PBI
  CORE <--> BRIDGE
  CORE --> STORE
  CORE --> CRED
  POLICY --> CORE
  CORE -->|"HTTPS, metadata by default"| GW
  GW --> LLM
  CORE -.->|"direct, e.g. personal profile"| LLM
```

### 3.1 Trust boundaries

| ID | Boundary | What crosses it | Control |
|---|---|---|---|
| TB1 | UI and core | A local channel | Must be reachable only from the launching user's session (§7.3). |
| TB2 | Core and the MCP server / Desktop | A local process and Desktop's local Analysis Services port | The same mechanism DAX Studio and Tabular Editor use. Tool allowlist and runtime guard on every call (§8.2). |
| TB3 | Device and LLM endpoint | HTTPS to one host | The only network egress for content (§5, §7). |
| TB4 | Admin policy and user settings | Files on disk | Machine policy is admin-writable only and wins. Merges only tighten (§8.3). |

### 3.2 What the client can and cannot guarantee

Client-side controls (permission modes, the runtime guard, policy, budgets) prevent mistakes and casual misuse. They cannot stop a user with local administrator rights who sets out to modify the app. Controls that must hold against that user belong where the user cannot reach them:

- **Identity:** per-user sign-in to the endpoint (Entra ID, AWS IAM Identity Center, Google identity) instead of shared keys.
- **Gateway:** DLP, logging, a model allowlist and quotas at a gateway the organization runs.
- **Network:** egress allowlisting to the one endpoint host.
- **Provider:** spend limits, and retention terms in the contract.

That is why the recommended enterprise pattern routes through an endpoint the organization controls (§5.4). Organizations that need the client itself out of users' reach can use the Strict tier, which runs the app on managed single-user cloud PCs where users are not administrators and the network is locked down (§17.1).

## 4. Data inventory, classification and egress

### 4.1 Data classes

| Class | Examples | Leaves the device | Stored locally |
|---|---|---|---|
| **C0** App content | System prompts, tool schemas, the app guide, standards text | Yes, to the endpoint | In the install |
| **C1** Model metadata | Table, column and measure names; DAX expressions; descriptions; relationships; format strings; PBIR report layout | Yes, at Tier 1 | Transcripts, snapshots, logs |
| **C2** Model data | DAX query results the agent reads; previews attached to chat; variable evaluations; data-level relationship metrics; screenshots of rendered report pages | Only at Tier 2 | Transcripts, if it was sent |
| **C3** User content | Chat messages, attached reference images | Yes, at Tier 1 | Transcripts |
| **C4** Credentials | API keys, access tokens | Only as authentication to the endpoint | Windows credential store / DPAPI |
| **C5** Operational records | Audit and action logs, usage counters | No | Logs |

**Metadata is not automatically harmless.** Column names (`Salary`, `NationalID`), descriptions and literals inside DAX can be confidential, or even personal:

```dax
Key Account Revenue =
// Illustration only: business logic that embeds a customer name and a discount threshold.
// Sending this measure to an LLM sends both.
CALCULATE (
    [Revenue],
    'Customer'[Customer Name] = "Acme Corporation",
    'Sales'[Discount Pct] > 0.35
)
```

Classify C1 as at least *Internal*, and as *Confidential* where object names or business logic are sensitive.

**Rendered visuals are data.** Report Studio's screenshot review loop sends images of rendered report pages to the endpoint, and those images show values. The inventory does not tie this to Full Model Access, so it appears to happen in Standard mode too [verify in POC]. This brief proposes treating page screenshots as C2, Tier 2. [Planned: [D-08](../brainstorm/open-questions.md#d-08)]

### 4.2 Egress tiers (dial 1): what may leave the device

| Tier | Name | Content sent | POC equivalent | Enterprise baseline |
|---|---|---|---|---|
| 0 | AI off | Nothing | No endpoint configured | Always available |
| 1 | Metadata | C0, C1, C3 | Standard mode | Default |
| 2 | Metadata and data | Tier 1 plus C2 | Full Model Access | Off until a DPIA covers it; then enabled per group |

**Effective tier = the lowest of** the machine policy's maximum, the endpoint's approved tier and the user's current choice. [Planned]

**Query results can be large.** Microsoft's server returns up to 1,000 rows per DAX query by default, and up to 100,000 when asked (its changelog, 0.5.0-beta.14). At Tier 2 the app caps the rows that reach the model. [Planned]

### 4.3 Split local preview from data egress [Planned: [D-07](../brainstorm/open-questions.md#d-07)]

The POC's *Full Model Access* bundles two different things:

1. **Local preview.** Workshop Preview, Compare outputs and Variable evaluation run DAX queries on the device and show the results to the user. Nothing leaves the device.
2. **Data egress.** The agent may run DAX queries and read the results, which sends C2 to the endpoint.

Many organizations will approve the first long before the second. Proposal: two separate policy switches, `local_data_preview` and `max_egress_tier: 2`.

### 4.4 Transparency to the user

- The Context panel shows exactly what accompanies each message, with a per-block token cost, and lets the user remove items. [POC]
- A first-run notice explains what is sent, where, and under which policy. [Planned]
- Each request's audit record lists the content classes and sizes sent, not the content. Full payload capture is opt-in, for audits. [Planned: [D-10](../brainstorm/open-questions.md#d-10)]

## 5. The LLM endpoint

### 5.1 One endpoint, no fallback

From [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md):

- Exactly one endpoint is active. A fresh install has none.
- The app never contacts another LLM host, never substitutes another model, and enables no provider-side model fallbacks.
- Retries go to the same endpoint and model only, a bounded number of times.
- When the endpoint fails, AI features pause with a clear reason. Local features keep working.
- Changing the endpoint is explicit, audited, and starts a new conversation by default.
- v1 supports Claude models. A version for OpenAI's GPT models (a "ChatGPT version") is planned as another endpoint type, never as a fallback: still one endpoint at a time ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)).

For reviewers that means **one processor in the data-processing agreement, one cost center, one kill switch, and one model behavior to evaluate.**

### 5.2 Personal and enterprise profiles

| | Personal | Enterprise |
|---|---|---|
| Configured by | The user, in Settings | IT through machine policy, or the user importing an IT-published endpoint file |
| Typical endpoint | Claude API with the user's own key | Claude in the organization's cloud tenant, or the organization's LLM gateway |
| Authentication | API key, kept in Windows Credential Manager | Sign-in with the work identity (Entra ID, AWS IAM Identity Center, Google). No keys on devices. |
| User can change it | Yes | No, when IT manages it |
| Policy can forbid it | Yes: `allow_user_endpoint: false` blocks personal keys at work | n/a |

Endpoint files contain no secrets, so IT can publish them freely. Format and flow are in the [endpoint spec](../architecture/llm-endpoint.md).

### 5.3 What to require from an endpoint before approving it

| Area | Ask |
|---|---|
| Contract | A DPA with the operator; whether customer data is used for training; the retention period or zero-data-retention terms; the subprocessor list. |
| Operator | Who actually runs inference. It differs by host (table below). |
| Models | Which model IDs are approved. Some models and API features carry their own retention requirements, so confirm eligibility for the exact model and features in use. |
| Residency | Region or deployment location. Anthropic-operated hosts support a per-request `inference_geo` setting; Bedrock, Vertex and Foundry are governed by the region or deployment you choose. |
| Identity | Per-user identity with conditional access, rather than a shared key. |
| Observability | Usage logs on the organization's side (gateway or provider console); spend limits or quotas. |
| Capabilities | Streaming and tool use (required); image input (Studio); prompt caching (cost). The app's preflight checks these. |

| Host | Operated by | Notes |
|---|---|---|
| Claude API | Anthropic | API keys; `inference_geo` supported |
| Claude Platform on AWS | Anthropic, with AWS IAM and AWS Marketplace billing | AWS SigV4 auth; same API surface as the Claude API |
| Claude Models on Google Cloud (Anthropic managed) | Anthropic, with Google IAM and Google Cloud Marketplace billing | Google credentials only. Set up as a separate Anthropic organization, so existing retention arrangements do not carry over automatically. |
| Amazon Bedrock | AWS | IAM; region-bound |
| Vertex AI | Google | Google credentials; global, multi-region or regional |
| Microsoft Foundry | Depends on deployment type: *Hosted on Azure* or *Hosted on Anthropic* | Entra ID or API key. Confirm the deployment type, and therefore whose terms apply, with procurement. |
| Organization gateway | The organization | Inherits the terms of whatever it routes to |

### 5.4 Recommended enterprise pattern

Point the app at an endpoint the organization controls.

- **Microsoft-centric organizations:** Claude in Microsoft Foundry with Entra ID sign-in keeps identity, billing and network policy inside the Azure tenant where Power BI already lives. [Planned: real sign-in to be vetted end to end, workboard T-16]
- **Organizations with an AI gateway:** point the app at the gateway. It holds the provider credentials, applies DLP and quotas, and logs centrally. If the gateway fails over between providers, that is the gateway owner's governed decision; the app still talks only to the gateway.
- **Personal endpoints:** fine for evaluation on non-confidential models. Disable them in production policy.

## 6. Identity, authentication and secrets

- Runs as the signed-in user. No service account and no elevation at runtime. [Planned: confirm installer requirements, [D-11](../brainstorm/open-questions.md#d-11)]
- Model access is the user's own Desktop session. The app holds no data-source credentials.
- Endpoint authentication follows §5.2. Keyless sign-in is preferred for enterprise profiles. [Planned]
- API keys are stored with Windows DPAPI [POC] or Windows Credential Manager [Planned], and never appear in config files, logs or diagnostics bundles [POC: keys excluded from bundles]. Enterprise profiles cannot read secrets from environment variables. [Planned]
- Sign-in tokens are cached in the user profile and protected with DPAPI. Entra ID sign-in uses the Windows account broker, so single sign-on and conditional access, including device compliance, apply. [Planned]
- Release builds do not use plaintext `.env` files. The POC already migrates them into DPAPI storage. [POC, Planned removal]

### 6.1 Who holds the keys

In the enterprise patterns **no API key sits on a laptop.** People sign in with their work identity; the real permission, or the real key, stays where IT controls it. IT then pins the pattern with the machine policy: `managed_endpoint` set, `allow_user_endpoint: false`, and `allowed_auth_methods: ["entra_id"]`. Personal keys can't be plugged in, and Settings shows the endpoint as *Managed by your organization* ([locked policy example](../../config/examples/endpoint-policy.locked.jsonc)).

| Pattern | On the user's device | Where IT controls access | How IT revokes or rotates | Tested so far |
|---|---|---|---|---|
| **Claude in Microsoft Foundry, Entra ID sign-in** | No key. A short-lived Entra ID token, cached and DPAPI-protected [Planned] | An Azure role assignment on the Foundry resource, plus conditional access | Remove the role or block the app registration: immediate | The Foundry client sends an Entra token on the wire (limit tests, stub token). Real sign-in: not yet (T-16) |
| **Organization LLM gateway** | No key. An Entra ID token for the gateway | The provider key sits in the gateway's vault; the gateway applies per-user quotas, logging and DLP | Disable the route or the user's access; rotate one key centrally | The gateway profile works through the client (limit tests). A real gateway: not yet |
| **Amazon Bedrock, or Claude Platform on AWS** | No static key. A short-lived AWS IAM Identity Center session | IAM permissions | Revoke in IAM Identity Center | The client path works with sign-in stubbed (limit tests) |
| **Vertex AI, or Claude on Google Cloud** | No key. Google credentials | A Google IAM role | Remove the role | The client path works with sign-in stubbed (limit tests) |
| **Claude API with organization keys** (discouraged at scale) | One API key per device, in Windows Credential Manager | A Claude Console workspace with spend limits | Revoke in the Console, then redistribute new keys | A real 401 is classified correctly (live test) |
| **Personal key** | The user's own key | Nobody: the user's own account | n/a | Blocked by enterprise policy (`allow_user_endpoint: false`) |

Keyless access to the first-party Claude API itself is a research item ([D-13](../brainstorm/open-questions.md#d-13)). Testing follows the same principle: in an organization, the live tests run in CI against the company's own deployment, and the pipeline signs in with its own federated identity (OIDC), so no person holds a key (workboard T-05).

## 7. Network

### 7.1 Outbound connections

| Destination | When | Notes |
|---|---|---|
| The configured LLM endpoint | While AI features are in use | HTTPS on 443 |
| Identity provider | Keyless sign-in only | Token acquisition and refresh |
| MCP runtime download | First run, POC only | Enterprise builds bundle the server's binary, so there is no download. They never run Microsoft's npm launcher, which installs a missing platform package from npm at run time (§12). [Planned] |
| Microsoft, from its MCP server | Whenever the server runs, per its README | Usage data, with no documented off switch. See below. |
| Microsoft, from WebView2's own processes | Seen in every window-shell spike run (2026-11-28) | HTTPS on 443 to Microsoft addresses, and to servers inside the PC's internet provider's network (likely a content cache). Not from our page, which loads only local files and makes no requests. What these are, and whether the app can turn them off: workboard T-24. [Open] |

Nothing else from our own code: no telemetry, analytics, crash reporting or update checks. [POC]

**Microsoft's MCP server is the exception.** Its README says: "The software may collect information about you and your use of the software and send it to Microsoft." It documents no way to turn this off (the README on GitHub and in the npm package, read 2026-11-27). Its model connections go to the local Power BI Desktop engine, and, for cloud models, which v1 blocks, to the configured Fabric host. Workboard T-17 finds out what it sends, and whether it still works with its outbound traffic blocked except to localhost. Accepting it or blocking it is [D-24](../brainstorm/open-questions.md#d-24).

### 7.2 Corporate network compatibility [Planned]

- **Proxy:** follow the Windows proxy settings by default; an explicit proxy URL is optional. PAC file support to be confirmed. [Open]
- **TLS inspection:** trust the Windows certificate store. Python HTTP clients commonly ship their own CA bundle instead of using the Windows store, and fail behind TLS-inspecting proxies. The app must use the OS store, for example through the `truststore` package.
- **Allowlisting:** one content host plus the identity provider, which is simple to express in a firewall or secure web gateway.

### 7.3 Local UI channel

**Decided ([ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md)): the product has no local web server.** The interface runs in a native window (Microsoft Edge WebView2) and talks to the Python core through an in-process bridge. There is no listening port for other machines, other users or web pages to reach. A release smoke test confirms the app opens no listening sockets. [Planned]

**Measured in the window-shell spike** (Windows, 2026-11-28): no listening TCP port anywhere in the app's process tree, at start, mid-conversation or the end. A reviewer running `netstat` will still see loopback TCP connection pairs inside the app's Python processes. They are Python's own wake-up channel for its asyncio loop on Windows: CPython builds `socketpair()` from a loopback TCP connection, closes the listener at once and checks the peer (CPython 3.13 source, read 2026-11-28). Nothing listens.

**POC only, until it is retired.** The proof of concept serves its UI from a local Streamlit server in the browser. While it is in use, it must:
- bind to loopback (`server.address`), because Streamlit otherwise listens on all network interfaces [verify in POC launcher];
- require a per-launch secret;
- keep XSRF and CORS protections on, and validate `Host` and `Origin`;
- turn off Streamlit's usage statistics (`browser.gatherUsageStats`, which is on by default) [verify in POC].

### 7.4 Local model connection

The MCP server connects to Power BI Desktop's local Analysis Services instance, the same mechanism DAX Studio and Tabular Editor use, so the app adds no new network exposure. Connections to remote XMLA endpoints are blocked by guard policy in v1. [Planned]

## 8. Governance controls (dial 2): what may change

### 8.1 Authority modes [POC]

| Mode | Behavior | Enterprise baseline |
|---|---|---|
| Read only | Code refuses every model write. Policy can never weaken it. | Forced for production-pattern files (§8.4) |
| Standard | The agent proposes; each write waits for the user's approval. | Default |
| Auto-approve | Writes land without a prompt; still recorded and mostly undoable. | Disallowed |
| Studio autonomy | A Studio session pre-approves measure and column writes. | Disallowed for the pilot, then revisited |

The current mode is also given to the model so it knows, for example, that it is read-only. Enforcement stays in code. [POC]

**A possible second layer.** Microsoft's server has its own `--readonly` mode, which "prevents any write operations to your semantic model" (its README, read 2026-11-27). It is set when the server starts, so changing the app's mode would mean restarting the server. T-15 showed that it lists the same tools but refuses every write when called, with a clear message. Whether to use it is still open: it is set at startup, so switching modes means restarting the server. [Open]

### 8.2 Code-enforced gates [POC]

- **Deny-by-default tool allowlist.** The POC allows 18 Power BI Modeling MCP tools; the product allows 17 at Tier 1, because transactions stay with the app (decision log row 28). The DAX query, trace and security-role tools are excluded unless data access is enabled. Microsoft's `accept_eula` tool is never allowed: a person accepts the license, not the agent (decision log row 23). [Planned]
- **Runtime guard.** Every tool call is inspected. Local file, PBIP, TMDL and BIM access through MCP tools is blocked. Writes are rejected unless approved.
- **Operation-level classification** [Planned; decision log row 26]. Unknown or new operations are refused until we classify them, so a server update can't widen what the AI can do.
- **No silent cascade deletes** [Planned; decision log rows 27 and 31]. Microsoft's Delete cascades by default, so the app turns that off.
  - Objects that exist only for the deleted one, such as a relationship on a deleted column, go with it and are listed on the approval card.
  - Calculations that reference it are deleted only if you tick them; the rest are kept and flagged.
  - Every proposed delete lists what it will indirectly break: the measures, calculated columns and tables, calculation items and security filters that use it, and the report pages whose visuals use it [Planned; decision log rows 32 and 33].
  - That list must come from a current view of the model. In the window-shell spike, Microsoft's server didn't see a measure added in Desktop until the app reconnected: it answers from a copy of the model taken when it connected. When the app refreshes its view is workboard T-25. [Open]
- **The app owns connections and transactions** [Planned; decision log row 28]. You pick the Desktop model and every call is held to it; the AI can't switch models or run transactions.
- **The classification itself.** Each of Microsoft's tools takes many operations, named in free text, so the guard classifies every operation itself. Unknown operations are refused. See the classes in [Microsoft's MCP server: its tools, and how we govern them](../architecture/mcp-tool-surface.md#3-operation-classes-draft).
- **Single choke point.** The guard, the pre-change snapshot and the audit record wrap every call.
- **The interface can't approve by itself** [Planned; decision log row 36; tested in the window-shell spike].
  - The window's page reaches the core only through a short list of functions. It can't reach the approval ledger.
  - An approval must name the change that's waiting and carry the fingerprint its card showed. Anything else is refused.
  - Model text is drawn as markdown. Any raw HTML in it is shown as text, never as HTML, and a sanitizer cleans what the markdown makes, as a second layer (decision log row 42). The window-shell spike tests this with a hostile reply. A stand-in model writes an `onerror` handler and a `<script>` into its answer: neither chat page may run them, each must show them as text, and an unsanitized handler proves the check works. The [security checks index](../testing/README.md#security-and-safety-checks-at-a-glance) lists every such check.
  - The page runs under a Content-Security-Policy: scripts only from the app's own files, with no inline script and no `eval`. Inline styles are allowed, because the DAX editor (Monaco) writes its own styles and has no nonce support. In WebView2, a control in the page proved the policy in force while the editor and the bridge worked (T-04 step 3), and again on both chat pages (step 4). Every report the policy makes is counted against the ones expected, so a real one can't hide among them (B-07). [Planned]
- **Risky changes ask twice** [Planned; decision log row 37]. After the approval card, a risky change gets one more confirmation inside the app before it runs. A user setting can skip the second prompt; the approval card itself always stays. Under the planned tighten-only policy layering (§8.3), an administrator can keep the second prompt on. Which operations count as risky is still to be set (workboard T-23).
- **Approval gate in code.** Setters refuse disallowed modes; accessors re-check policy.
- **Standards enforcement.** Measure writes that violate company standards are blocked.
- **Studio file access.** Studio edits PBIR files directly, so its file operations must be confined to the active project's report folder, with path-traversal checks. [Planned: verify in POC]

### 8.3 Policy layering

**POC.** Policy files (`mode_policy.json`, `guard_policy.json`, standards, skills) live in the app's `standards` folder and can be redirected with environment variables. The guard overlay can only tighten the built-in rules.

**Gap.** Environment variables belong to the user. A user could point the app at a permissive mode policy and switch auto-approve or Full Model Access back on.

**Proposal** [Planned: [D-06](../brainstorm/open-questions.md#d-06)]
- A machine layer at `%ProgramData%\PBICompanion\policy\`, writable only by administrators and deployable with Intune. An ADMX template later, if Group Policy shops ask for one.
- Every layer merges **tighten-only**: a user setting can make a rule stricter, never looser.
- Release builds ignore policy-path environment variables when a machine policy exists.
- At startup the app records which policy files loaded, with their SHA-256 hashes, in the audit log.
- One managed policy with sections for endpoint, egress, modes, features, production protection, retention, logging and budgets. The endpoint section is already specified in [`endpoint-policy.schema.json`](../../config/schema/endpoint-policy.schema.json).

### 8.4 Production protection [Planned]

- **`prod_path_patterns`** (for example `\\fileserver\BI\Production\*` or `*_PROD.pbix`): matching files open read-only and cap egress at Tier 1. Connected-file identity is already path-based, so DEV and PROD copies with the same file name stay distinct. [POC: path-based identity]
- **Sensitivity labels.** Respect Microsoft Purview sensitivity labels on Power BI files where they can be read; for example, *Highly Confidential* disables Tier 2 or AI entirely. [Open: [D-12](../brainstorm/open-questions.md#d-12), feasibility]

### 8.5 Kill switches

| Lever | Scope | Speed |
|---|---|---|
| Revoke the endpoint route, deployment or role assignment | Everyone | Immediate. With no fallback, there is nothing to route around it. |
| Policy `disabled_features: ["ai"]` or `["studio"]` | Targeted devices or groups | Next policy sync and app start. [POC: `studio`; Planned: `ai`] |
| Uninstall through Intune | Device | Next sync |

## 9. Change management and recoverability

- Each write takes a pre-change snapshot, writes paired decision and outcome audit events, and re-reads the target to confirm it landed. [POC]
- One-click undo with drift detection ("edited outside the app, undo anyway?") and undo-newer-first ordering. An undo adds a `Reverted:` entry instead of rewriting history. [POC]
- Undoable in one click: measures and columns (create, update, delete, rename, move), relationships (create, update, delete, rename), tables (update, rename), calculation items (update). Other operations are recorded with snapshots where possible. [POC]
- **Gap:** one approval can produce several writes with no transaction boundary. Proposal: group them as a change set that applies and rolls back as a unit. [Planned]
- **Gap:** table create and delete are not auto-undoable. [Planned]
- Desktop changes live in the open model until the user saves the file; Studio changes write PBIR files directly. For `.pbip` projects, source control remains the system of record. The app's undo is a convenience, not a backup.

## 10. Data at rest and retention

| Store | Location (POC) | Classes | POC | Proposed control |
|---|---|---|---|---|
| Chat transcripts (up to 200) | `%LOCALAPPDATA%\PBICompanion\companion.db` | C1, C3, and C2 if Tier 2 was used | Unencrypted SQLite | Retention in days; a "do not keep transcripts" option; encryption at rest or reliance on BitLocker [Open: [D-09](../brainstorm/open-questions.md#d-09)] |
| Audit log | `...\logs\companion_tool_audit.jsonl` | C1 payloads, C5 | Unencrypted | Redaction level; Windows Event Log copy (§11) |
| Action log | `...\logs\companion_action_log.jsonl` | C5 | Rotates at about 2 MB | Unchanged |
| Rollback snapshots (50 per file) | `...\snapshots\` | C1 | Unencrypted | Retention aligned with transcripts |
| Settings | `...\settings.json` | Configuration | n/a | Unchanged |
| Credentials | `%USERPROFILE%\.pbi_companion\credentials.dat` | C4 | DPAPI-encrypted | Windows Credential Manager [Planned] |
| Microsoft's MCP server: audit logs and settings | `%LOCALAPPDATA%\Microsoft\powerbi-authoring-mcp\` (`Logs\`, `config.json`) | C5. In T-15 they held no object names, table names, DAX or results, for reads, queries and writes | Written by Microsoft's server. Logs are kept 7 days, without tenant, user or network request fields (its README) | Point the logs at a protected folder with `PBI_MODELING_MCP_AUDIT_LOG_PATH`, and align retention [Open] |

Also proposed: a *Delete all local data* command and an uninstall option to purge everything [Planned]. The diagnostics bundle already excludes keys and makes transcripts opt-in [POC]; add a preview of what will be included before export [Planned].

## 11. Logging, audit and monitoring

**POC.** Paired decision and outcome events with call id, duration and status; a runtime-guard audit view; a user action log; one session id across both logs; a diagnostics bundle.

**Microsoft's server keeps its own audit log:** daily JSON-lines files of audit metadata, kept seven days (its README, read 2026-11-27). It is independent of ours, so it is a second record of what ran. IT can redirect it with `PBI_MODELING_MCP_AUDIT_LOG_PATH`. In T-15 it recorded each read and change as a `ReadByPowerBIMCP` or `ModifiedByPowerBIMCP` event on the model. Each event carries the MCP tool, the operation and the result. It recorded no connection calls.

**Proposed** [Planned]
- **A Windows Event Log channel** for security-relevant events: session start, policy loaded (with hashes), endpoint configured or changed, mode changes, approvals, writes, undos, policy refusals, endpoint errors. Existing forwarders for Microsoft Sentinel, Splunk and similar tools pick these up, so no custom SIEM integration is needed.
- **Redaction levels.** `metadata` by default: object names and operations, no DAX bodies or prompts. `full`: payloads, for investigations. [Open: [D-10](../brainstorm/open-questions.md#d-10)]
- **Tamper evidence.** Hash-chained entries in the local JSONL logs make edits detectable. Event Log forwarding covers deletion.
- **Per-request endpoint records.** Model, tokens, latency, status and retries. Never prompt content by default.

## 12. Software supply chain and distribution

**POC.** Pinned dependencies, Dependabot, a CycloneDX SBOM, CI on Windows with Python 3.12 and 3.13, a release workflow gated on the test suite and an executable smoke test, MIT license.

**Proposed** [Planned]
- **Signed binaries and installer** (Authenticode), so AppLocker and WDAC publisher rules can allow them.
- **Bundle and pin every runtime:** Python, the Power BI Modeling MCP server (exact version and hash, no `@latest`, no first-run download) and the Desktop bridge (no global `npm install`). For the MCP server, that means shipping its platform binary, starting it with documented flags only (decision log row 29), and never running Microsoft's npm launcher: if the platform package is missing, the launcher runs `npm install` at run time (its `index.js`, version 1.0.1). Microsoft also documents a standalone download of the binary (its GitHub README, read 2026-11-27).
- **No executable content written to user-writable folders at runtime.** It is a common reason WDAC and EDR tools block apps.
- **Dependency vulnerability scanning in CI**, an SBOM attached to every release, and build provenance attestations. [Open]
- **Packaging** as MSIX or an Intune Win32 app, per-user install, updates controlled by IT, no auto-update. [Open: [D-11](../brainstorm/open-questions.md#d-11)]
- **EDR false positives.** PyInstaller-built executables are often flagged; signing and submission to the EDR vendor go on the release checklist. In T-18, unsigned one-folder builds of the Python core passed a Microsoft Defender scan, and real-time protection removed nothing. That was one Windows 11 machine on 2026-11-28; other EDR products and downloaded copies are untested.
- **Size.** The Python core is about 62 MB with Pydantic AI and 53 MB without it. Microsoft's server adds 40 MB, before the window shell (T-18).
- **The model layer.** Pydantic AI on the official Anthropic SDK ([ADR-0005](../adr/0005-model-layer-pydantic-ai.md), decided 2026-11-28). It brings 13 more packages than the SDK alone, all under permissive licenses, and 8.5 MB, but far less code of our own. Versions are pinned, and every upgrade passes the limit suite first.

**Third-party components**

| Component | Publisher | Role | Notes |
|---|---|---|---|
| Power BI Desktop | Microsoft | Host application, installed by the user | Unchanged by the app |
| Power BI Modeling MCP server | Microsoft | Executes model operations | Generally available since 1.0.0 (2026-09-25, its changelog). The npm package files say MIT, but use requires accepting Microsoft's separate license (EULA); its terms are still to read (T-07). May send usage data to Microsoft (§7.1). Pin 1.0.1, and ship the binary, not the npm launcher. |
| Power BI Desktop bridge CLI | Microsoft (npm `@microsoft/powerbi-desktop-bridge-cli`) | File identity, reload, screenshots | Optional; confirm license and support status |
| `skills_for_fabric` report-authoring skills | Microsoft | Studio guidance, vendored | MIT |
| Anthropic Python SDK | Anthropic | Endpoint client | MIT [Planned] |
| Microsoft Edge WebView2 Runtime | Microsoft | Renders the app window | Evergreen runtime, kept up to date automatically by Microsoft [Planned] |
| marked 18.2.0 | Open source | Draws markdown in the chat page | MIT (its package file, read 2026-11-29). Raw HTML in a reply is shown as text (decision log row 42) [Planned] |
| DOMPurify 3.4.18 | Open source | Cleans the chat page's HTML, as a second layer | MPL-2.0 or Apache-2.0 (its package file, read 2026-11-29) [Planned] |
| pywebview 6.2.1 | Open source | Native window around the interface | BSD 3-Clause (its package metadata, read 2026-11-28). Chosen by the window-shell spike (decision log row 39) |
| Monaco Editor 0.57.0 | Microsoft, open source | The DAX editor | MIT. It bundles DOMPurify 3.4.15 (MPL-2.0 or Apache-2.0) and marked 14.0.0 (MIT), per their package files, read 2026-11-28. Built with esbuild 0.28.2 (MIT), which isn't shipped [Planned] |
| Streamlit | Snowflake | UI in the POC only | Apache 2.0; retired by [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) |
| Python | Python Software Foundation | Runtime, bundled | PSF license |

## 13. AI-specific risks and controls

Mapped to the OWASP Top 10 for LLM Applications (2025).

| Risk | How it shows up here | Controls |
|---|---|---|
| LLM01 Prompt injection | Instructions hidden in measure descriptions, DAX comments, object names, PBIR files or reference images | Approval gate in code; deny-by-default tools; runtime guard; model content framed as untrusted data in prompts; auto-approve off in the enterprise baseline |
| LLM02 Sensitive information disclosure | Metadata or data sent to the endpoint; secrets in logs | Egress tiers; an approved endpoint; the Context panel; log redaction; keys never logged |
| LLM03 Supply chain | A compromised dependency or MCP runtime | Pinned and hashed components; SBOM; signing; no runtime downloads |
| LLM04 Data and model poisoning | Tampered standards or skills files steering the agent | Admin-only policy location; tighten-only merges; file hashes recorded at startup |
| LLM05 Improper output handling | Invalid or harmful DAX or PBIR applied; a reply drawn as HTML in the app window | Validation checks before apply; the Studio validate step; truncated or invalid tool calls never execute; raw HTML in replies shown as text, markdown sanitized, and the page policy blocks inline script and `eval` (§8.2) |
| LLM06 Excessive agency | The agent changing more than was asked | Approval per write; Read only; production protection; Desktop-only scope; Studio file confinement |
| LLM07 System prompt leakage | Prompt contents shown to the user | Prompts hold no secrets or access rules; enforcement lives in code |
| LLM08 Vector and embedding weaknesses | Not applicable | No vector store. The model index search is local and rebuilt from the live model. |
| LLM09 Misinformation | Plausible but wrong DAX | Standards checks; Compare outputs; Explain change; human approval. The user stays the author of record. |
| LLM10 Unbounded consumption | Runaway loops or cost | Output token ceiling; timeouts; bounded retries; cost display; per-user budgets as a guardrail and provider quotas as the control |

**Human oversight.** In the enterprise baseline every write is approved by a person who sees the exact change, can preview and compare it, and can undo it. Audit records name the user, the endpoint and the model for every change.

## 14. Privacy and regulatory considerations

*Starting points for privacy and legal teams. Not legal advice.*

- **GDPR and UK GDPR.** Tier 1 usually involves little personal data, but not none (§4.1). Tier 2 is likely to process personal data from models: expect a DPIA, a DPA with the endpoint operator, residency choices and an entry in the record of processing activities.
- **Residency** is set by the endpoint's region or deployment, plus `inference_geo` where supported. The app records the declared region with every request; it cannot verify it.
- **EU AI Act.** A productivity assistant for BI developers does not obviously fall into the high-risk categories, and users know they are working with an AI system. Confirm with counsel.
- **AI management frameworks.** This brief, the ADRs and the risk register are meant to feed NIST AI RMF (Govern, Map, Measure, Manage) and ISO/IEC 42001 processes. [Open: a formal mapping, if the AI governance board requires one]
- **Regulated data** (health, financial, public sector). Keep Tier 2 off unless the endpoint is covered by the agreements those regimes require.

## 15. Residual risks and known limitations

| Risk | Preliminary rating | Mitigation | Status |
|---|---|---|---|
| Prompt injection through model content steers proposals | Medium | Human approval is the backstop; no auto-approve in the baseline; untrusted-content framing | POC and Planned |
| Metadata itself is sensitive | Medium | Classify C1; approve the endpoint for it; production caps | Planned |
| Client-side controls defeated by a local admin | Medium | Hard controls at the endpoint, gateway and network | By design (§3.2) |
| Multi-write proposals have no transaction boundary | Medium | Change sets | Planned |
| Hung tool calls are not detected live | Low | Watchdog, timeout and cancel | Planned |
| An MCP tool error ends the agent turn | Low | Let the agent read the error and correct itself | Planned |
| History and Undo need the Desktop bridge and a saved file | Low | Bundle the bridge; prompt to save | Planned |
| Report usage outside the open report is invisible | Low | Bloat findings labeled advisory | POC |
| An endpoint outage stops AI features | Accepted | Local features continue; high availability through a gateway | By design (ADR-0001) |

## 16. Operations and support

- **Ownership:** a product owner, a security contact and a support queue, to be named. [Open]
- **Incident response:** pull a kill switch (§8.5), collect the diagnostics bundle, reconstruct actions from the audit trail.
- **Failure behavior:** endpoint failures are classified and shown on the endpoint card; the app never reroutes ([spec §9](../architecture/llm-endpoint.md#9-failure-handling)).
- **Accessibility:** target WCAG 2.2 AA and produce an Accessibility Conformance Report (VPAT) for procurement. [Planned]
- **User guidance:** the in-app guide and *How this app works* [POC]; an acceptable-use notice on first run [Planned].

## 17. Rollout path

| Phase | Who | Settings | Exit criteria |
|---|---|---|---|
| Pilot | 5 to 10 BI developers | Tier 1, Standard mode, no Studio autonomy, DEV files only | No unresolved high findings; audit trail reviewed |
| Limited | BI CoE and champions | As the pilot, with Studio enabled | Support load understood; cost within budget |
| General | All BI developers with Desktop | The baseline in Appendix A; Tier 2 by group after a DPIA | Governance sign-off |

**Admin checklist:** approve the endpoint (§5.3) → publish the managed policy (Appendix A) → deploy the signed package → forward the Event Log channel → communicate the acceptable-use notice → schedule a 90-day review.

### 17.1 Deployment tiers

One build, two places to run it ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)).

| Tier | Where the app runs | Best for | Key conditions |
|---|---|---|---|
| **Standard** | The user's managed Windows 11 device | Most BI developers | Machine policy, signed package, egress Tier 1 baseline |
| **Strict** (future) | A managed, single-user cloud PC: Windows 365, or a personal Azure Virtual Desktop host | Regulated teams, and anywhere client-side controls must hold against local administrators | Users are not administrators; network allows only the LLM endpoint, identity provider and git host; clipboard and drive sharing off; PBIP projects in git |

Shared multi-session hosts are not supported in either tier. What IT provides for the Strict tier, and the checklist before offering it, are in the [delivery plan](../plan/delivery-plan.md#3-future-tier-strict-managed-cloud-pc).

---

## Appendix A. Enterprise baseline settings (illustrative)

| Area | Setting | Baseline | Why |
|---|---|---|---|
| Endpoint | `managed_endpoint` | The organization's endpoint, locked | One approved processor |
| Endpoint | `allow_user_endpoint` | `false` | No personal keys at work |
| Endpoint | Auth method | Entra ID, IAM or Google sign-in | No secrets on devices |
| Egress | `max_egress_tier` | `1` | Data egress needs a DPIA first |
| Data | `local_data_preview` | The organization's choice | Nothing leaves the device |
| Modes | Auto-approve | Disallowed | A person approves each write |
| Modes | Studio autonomy | Disallowed in the pilot | Expand on evidence |
| Production | `prod_path_patterns` | Production share and naming patterns | Read-only on production copies |
| Retention | Transcripts | 30 days | Keep less stored metadata |
| Logging | Event Log channel | On, metadata level | SIEM visibility without content |
| Budgets | Per-user daily tokens | Set | A guardrail; the hard limit sits at the provider or gateway |

The endpoint rows are specified now (see the [examples](../../config/examples/)). The other sections still need a schema. [Planned]

## Appendix B. Questionnaire crosswalk

Where this brief answers common vendor-security questionnaire items.

| Questionnaire item | Section |
|---|---|
| Data flow diagram | §3 |
| Data classification and egress | §4 |
| Third parties and subprocessors | §5.3, §12 |
| Authentication, SSO, MFA | §5.2, §6 |
| Encryption in transit and at rest | §7, §10 |
| Logging and audit | §11 |
| Administrative controls and policy | §8 |
| Secure development and SBOM | §12 |
| Incident response and kill switch | §8.5, §16 |
| AI risk management | §13, §14 |
| Data retention and deletion | §10 |
| Alternatives evaluated | Appendix C |

## Appendix C. Alternatives considered

Reviewers often ask "why not use X?" Details are in the [decision log](../decisions.md).

| Alternative | What it is | Why not, for this app |
|---|---|---|
| Copilot in Power BI Desktop | Microsoft's built-in assistant | Needs Fabric F2+ or Premium P1+ capacity, runs only on Microsoft's AI service, and does not enforce company standards or take per-change snapshots. Complementary, not a replacement. |
| Tabular Editor 3 AI Assistant | An AI assistant inside a commercial modeling tool | Rejected: its interface doesn't fit our users' workflow, and it covers semantic models only. |
| Open WebUI | A self-hosted, multi-user chat website | Runs on a server, so it can't reach each user's local Power BI Desktop. Our safety controls would become plugins in its codebase, and it is chat-only. Full comparison: [Open WebUI vs. the native desktop app](../architecture/open-webui-vs-native-desktop-app.md). |
| Microsoft's Power BI Modeling MCP server in VS Code or Claude Desktop | A zero-build option | No standards enforcement, snapshots, undo history or Health view, and Microsoft's server does not edit report pages. |
| A remote editing service (files in OneDrive or SharePoint, or published models) | A server-side agent | .pbix files can't be edited on a server; PBIP edits there lose the live engine; published-model edits hit production and need capacity; one service would hold everyone's access. |
