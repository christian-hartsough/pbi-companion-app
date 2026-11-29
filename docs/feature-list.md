# Feature list

> **What this is:** the features this app aims for, written down before the build. Everything here is planned, not
> built; which features ship first is workboard T-03. Later decisions changed a few:
> - §21 is settled by [ADR-0001](adr/0001-single-llm-endpoint-no-fallback.md) and [ADR-0004](adr/0004-claude-first-chatgpt-later.md): one plugged-in endpoint, no fallback.
> - §24: the endpoint is set by an endpoint profile ([spec](architecture/llm-endpoint.md)), and policy never comes from a user's environment variables in release builds ([brief §8.3](enterprise/enterprise-readiness-brief.md#83-policy-layering)).
> - Enterprise hardening lives in the [Enterprise Readiness Brief](enterprise/enterprise-readiness-brief.md).
>
> Core principle: **Claude proposes, Microsoft's Power BI Modeling MCP server executes, and the app governs.**

---

## Table of Contents
1. [Platform, Install & Launch](#1-platform-install--launch)
2. [Onboarding & App Shell](#2-onboarding--app-shell)
3. [Connection Management](#3-connection-management)
4. [Chat View](#4-chat-view)
5. [Permission Modes](#5-permission-modes)
6. [Calculation Workshop (right-hand dock)](#6-calculation-workshop-right-hand-dock)
7. [DAX Editor](#7-dax-editor)
8. [Validation & Style-Guide Checks](#8-validation--style-guide-checks)
9. [Preview, Compare & Variable Evaluation (Full Model Access)](#9-preview-compare--variable-evaluation-full-model-access)
10. [Model Skills](#10-model-skills)
11. [Report Studio](#11-report-studio)
12. [Session History, Undo & Action Log](#12-session-history-undo--action-log)
13. [Model View (Model Map)](#13-model-view-model-map)
14. [Relationship Builder & Precheck](#14-relationship-builder--precheck)
15. [Health View](#15-health-view)
16. [Mini Messenger](#16-mini-messenger)
17. [Settings](#17-settings)
18. [Token, Cost & Cache Accounting](#18-token-cost--cache-accounting)
19. [Safety & Governance Model](#19-safety--governance-model)
20. [Policy Files (Admin Customization)](#20-policy-files-admin-customization)
21. [LLM Endpoint](#21-llm-endpoint)
22. [Local Data Storage](#22-local-data-storage)
23. [Support & Diagnostics](#23-support--diagnostics)
24. [Configuration](#24-configuration)
25. [Developer, Build & CI](#25-developer-build--ci)
26. [Known Hard Problems](#26-known-hard-problems)

---

## 1. Platform, Install & Launch

| Feature | Details |
|---|---|
| Platform | **Windows 10/11 only**, with Power BI Desktop. No macOS/Linux build planned. |
| Model sources | Any `.pbix` or `.pbip` open in Power BI Desktop (live connection; no project folder to configure). |
| Launch | Opens the app's own window ([ADR-0006](adr/0006-window-shell-and-chat-page.md)); asks for an API key on first run; starts Microsoft's MCP server. |
| MCP server | Ships with the app at a pinned version; nothing is downloaded at run time ([brief §12](enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution)). |
| Packaged app | One Windows package, checked by a smoke test before release. |
| Desktop bridge (optional, needed for History/Undo & Studio screenshots) | Node.js + `npm install -g @microsoft/powerbi-desktop-bridge-cli`. Identifies which file is open (by path), reloads Desktop, takes page screenshots. |
| No telemetry | Our own code talks only to the one configured endpoint. No analytics, crash reporting, or update check. |

## 2. Onboarding & App Shell

- **Welcome dialog** shown once per session with a **Begin** button.
- **Two-step setup flow** in the agent's voice: *Step 1 – Start agent* (opens the local MCP workspace) → *Step 2 – Connect* to an open Desktop model (with **Refresh models**).
- **"How this app works"** dialog renders the app guide (the same doc the agent reads through its knowledge lookup tool, so UI and agent can't drift) + **Ask the agent about this** button.
- **Sidebar**: app name, *Agent running* / *Connected* status cards (file name on hover), Disconnect, Restart App, **Recent chats** slots, **TOOLBOX** nav (Chat / Model / Health), How this app works, Settings.
- **Collapsed icon rail**: slim vertical bar (like Power BI Desktop's) with status dots, Chat/Model/Health icons and Settings, highlighting the active view.
- Favicon & brand artwork embedded, so nothing loads from the internet.

## 3. Connection Management

- Discover open Power BI Desktop instances; pick from a dropdown; **Connect**, **Refresh**, **Disconnect**, **Restart App** (closes MCP session and clears agent state).
- One MCP session held open for the app's session.
- **Connected-file identity** via the Desktop bridge (path-based, so same-named DEV/PROD files are kept separate); matches the right window when several files are open; "Check again" retry.
- Model metadata **snapshot cache** shared by Workshop, Health and chat context; invalidated the moment a write lands; staleness detection so views never draw a pre-write snapshot.

## 4. Chat View

- **Guarded conversation with the live model**; streamed responses with a live "what the agent is doing" status narrator.
- **Empty-state suggestion chips**: **App Tour**, **Workshop a Calc**, **Model Overview**, **Health Check**.
- **New chat** button (with per-conversation usage/cost/savings line).
- **Recent chats**: sidebar shows the **last 3**; each remembers transcript, tagged measure/context and attached skill. Stored locally, up to **200** retained. Chats record which app runs (session ids) touched them.
- **Bounded transcript**: renders in batches of **40** with **Load earlier messages (N hidden)**.
- **Approve change / Reject change** buttons on every proposed model write — enforced in code, auto-scrolled into view.
- **Context panel** (left side, toggled by **Context** button): shows exactly what context accompanies each message; remove (×) or **Restore** automatic context items; **"What this costs · ~N tokens"** block-by-block cost of the next turn's packet.
- **Pinned calculation context**: tag/pin rolodex calculations (multi-object ready); drag a Rolodex formula onto the chat (whole chat panel lights up) to attach it **and** open it in Focus; duplicate whole-formula context is de-duplicated.
- **Attached DAX fragments** banner above the composer, with **Discard**.
- **"N/M tools active"** label under the composer → deep-links to the Settings tools panel.
- **Permissions** popover under the chat box (see §5); shows "Permissions ⚠" when elevated.
- **Report-intent detection**: a message that reads like "build a report page/dashboard/visual" triggers an inline offer: **Start Studio session and continue** / **Continue without Studio**.
- **Per-response usage popover** (`… tok · … saved`) and one-line cache-reuse notes per reply.
- **Thinking lock**: disarms stale buttons while a blocking agent turn runs (prevents duplicate clicks).
- Clear, friendly formatting of guardrail blocks vs. unexpected errors; detection of Desktop modal-dialog errors.
- Rejected tool calls: server reason is handed back to the agent so it can correct the call in the same turn; the system prompt tells the agent to call the tool's `Help` operation and rebuild the payload.

## 5. Permission Modes

| Mode | Behavior |
|---|---|
| **Standard** (default) | The agent proposes every model change and waits for approval. Reads metadata freely; cannot touch data. |
| **Full Model Access** | Unlocks default-blocked data tools (DAX query, trace, RLS). Enables Preview, Compare and Variable evaluation. **Sends model data to the LLM provider**; gated behind a data-exposure warning/request card (**Enable / Not now / Cancel**). |
| **Auto-approve** | "Trusted mode": changes (incl. new measures and deletions) land immediately with no approval prompt; still recorded and mostly undoable. |
| **Read only** | Strongest gate: code refuses any model write; no approval prompt appears. Turning it on switches Auto-approve off. Never gateable by policy (it only restricts). |
| **Studio autonomy** (gateable) | A Studio session pre-approves measure/column writes. |

- Modes can be disallowed or locked by the mode policy (§20); toggles show "Turned off/Locked on for this deployment by mode policy."
- Mode state is folded into the agent's mode prompt packet, so a forced read-only deployment *tells the model* it's read-only.

## 6. Calculation Workshop (right-hand dock)

Full-height, **width-resizable** dock (width persisted) with tabs **Workshop | Studio | Session History**; **Open Panel / Close Panel**.

**Rolodex (calculation list)**
- Pre-seeded with **every measure and calculated column** in the model; most-recently-touched first; drafts pinned on top with a *Draft* badge; label format `Table[Calc]`.
- **Search calculations**; paged at **40** per page.
- Per row: **Open** (into Focus), **Add to chat context**, **Delete** (with inline Are-you-sure **Yes/No**; blocked in Read only).
- **+ Measure** / **+ Calc column** create flow: **Name**, **Destination table**, **Business description**, **Format** (incl. Dynamic → **Custom format string**), **Cancel new calculation**.
- Open-existing picker: **Existing calculation** → **Open in workspace**.

**Formula modes** — segmented switcher: **Rolodex / Focus / Compare**.
- **Focus**: the full formula in the live DAX editor; action row **Reset** (restore live baseline), **Close**, **Apply**, **Preview**; Apply explains why it's unavailable when it is; inline apply errors under the row; status line with **Details** popover for warnings.
- **Compare**: implemented (live) vs current draft side-by-side diff; **Revert current**, **Compare outputs**, **Apply current**; **Changed output sample** expander.
- Inline previous-to-draft diff.

**Workshop toolbar**
- **Aa** — cycle formula font size (10 / 12 / 14 / 16 px; default 12).
- **✓ Style guide check** popover, with **Fix it** (apply required format) and **Ask the agent** (explain findings before changing).
- **🔗 References** popover — peek definitions of referenced objects + **Find References** (where the calc is used); **Load reference map**; report-layer usage labeled honestly when unavailable.
- **🕘 Iteration history** — last **10** versions, **Revert** to any; **Explain change** asks the agent what a change does to results.
- **Typo hints** — one-click **Fix** to replace a misspelled reference.
- **Retry live formula** when the live formula couldn't be read.
- Workshop re-reads the open calculation when you switch back (so it reflects undos), keeping unapplied drafts.
- Agent formula proposals are staged as Workshop drafts.

**Calculated-column helpers**
- **Recalculate {table}** button (recomputes calculated columns/relationships; does not re-import data) and **Always do this on Apply** auto-recalculate option — the in-app answer to Desktop's "Refresh now" banner.

## 7. DAX Editor

Built on Monaco ([ADR-0006](adr/0006-window-shell-and-chat-page.md)):
- **Ranked autocomplete**: variables in the formula → measures referenced/in home table/related tables → columns (home, related, model; hidden ranked lower) → tables → DAX functions (with signatures from shipped DAX function docs).
- **Inline diagnostics** with source ranges: leading `=` (error), unmatched `(` `)` `[` `]` (error), likely typos (typo), unsafe division, bare `SELECTEDVALUE`, volatile functions in columns (warnings).
- **Double-click peek cards** for measures/columns (description, dependencies, relationships) and "Not found in the model" cards.
- **Editor actions**: **Ask the agent** about a selection, **Add as context** (attach fragment), **Run in isolation** (run fragment as its own read-only DAX query; **Exit isolation**, **View fragment query**).

## 8. Validation & Style-Guide Checks

Metadata-only checklist, each **pass / warn / fail**:
- Expression present · No leading equals sign · Balanced parentheses · Balanced brackets · Balanced string quotes
- Referenced tables exist · Referenced columns exist · Referenced measures exist (handles virtual-column aliases & same-table columns)
- Naming standard · Business description (fail if `require_description_on_create`) · Required format string (severity from rule) / Format string set
- **Style guide**: VAR/RETURN for multi-step logic (complex = >180 chars or >1 CALCULATE) · Variables declared before use · Comments on complex logic (≥3 VARs)
- **DAX safety**: Safe division (suggest `DIVIDE()`) · SELECTEDVALUE fallback · Volatile functions in columns (TODAY/NOW/UTCNOW/RAND/RANDBETWEEN)
- Filter-safety patterns (risky-DAX patterns from standards) · Approved calendar table (time-intelligence functions must reference an approved calendar)

## 9. Preview, Compare & Variable Evaluation (Full Model Access)

Tabs **Preview | Variables** appear in Focus only when Full Model Access is on:
- **Preview / Refresh**: run the draft as a DAX query; Power BI-style callout for scalar results, table otherwise; options **Rows returned**, **Preview as**, **Group by**; session-only preview context choices.
- **Context** and **Performance** popovers — measured query time plus server timings when available.
- **Compare outputs**: evaluate live vs draft under the same context, with deterministic row/cell difference summary.
- **Evaluate Variables**: step through each top-level `VAR` then `RETURN` (clickable **Formula steps**), each evaluated via guarded read-only fragment queries; five-row result tables.

## 10. Model Skills

Reusable multi-object patterns from an editable skills library (§20). **Skills** popover in chat: **Attach / Attached**, **Detach**, **Run skill**. The agent checks fit, customizes to the model, and walks through step by step.

| Skill | Purpose |
|---|---|
| ♻️ **Extract Repeated DAX** | Consolidate copy-pasted DAX into one definition: (1) DAX UDF → (2) hidden shared measure → (3) calculation group. First step probes `function_operations` for UDF support; caller rewrites one proposal at a time. |
| 🎨 **Dynamic Legend** | Disconnected `'Legend Selector'` table + `SELECTEDVALUE`/`SWITCH` measure to switch legend categories at runtime. |
| 🎛️ **Dynamic Slicer** | Disconnected selector table drives `SWITCH`/`CALCULATE` wrapper measures. |
| ⏱️ **Time Intelligence** | Calculation group or explicit wrappers for YTD, PY, YoY % on a marked date table. |
| 🍕 **Pizza Slicer** | `UNICODE Slice = UNICHAR(127829)` + prioritized check measures marking the most granular active slicer. |

Each skill defines: problem, architecture, required objects, relationships, example measures, setup order, trade-offs, common mistakes.

## 11. Report Studio

Report-construction sessions authored into the open **PBIR** (`.pbip`) report.
- **Start Studio session / End session / Reset direction**; "SESSION ACTIVE" badge.
- Request flow: inspect context → ask **0–2** clarifying questions → build autonomously (create needed measures/columns first, then pages/visuals) → list everything created/changed.
- **Reference images**: attach images to a message as design targets (mimic / avoid / preserve guidance).
- Side-panel cards: **Target** (report/page/action), **References**, **Design direction** (audience, purpose, key message, priority, style, theme, page type, density), **Build plan**, **Applied changes**, **Studio standards**.
- A Studio authoring tool for the agent, with operations: locate/inspect, list_pages/inventory, reference_topics, read_reference, cli_query, validate, list_files, read_file, edit_files, create_page, screenshot.
- **Hot-reload** into the open Desktop instance when possible; authoring-status line (ready / blocked with reason).
- **Screenshot render-review loop**: screenshots via the Desktop bridge are fed back to the agent to compare against the reference.
- **Undo last Studio change** (LIFO).
- Uses vendored Microsoft `skills_for_fabric` report-authoring skills (MIT); guided by the Studio standards (§20: layout, typography, containers, visuals, color).
- Studio structural token benchmark shown in Savings.
- Can be removed entirely with `disabled_features: ["studio"]`.

## 12. Session History, Undo & Action Log

Workshop **Session History** tab with sub-tabs **Model Change History | Action Log**.
- **Per file and per session**: rows grouped "This session" / "Session started … UTC"; paged (**‹ Prev / Next ›**, 8 per page).
- Row: status icon (✅ applied, ⚠️ unconfirmed, ↩️ reverted), description, UTC time, **Details** popover (tool, status, requested payload, pre-change snapshot), **↩ Undo**.
- Undo safety: **"undo newer first"** when a later change touched the object; **drift check** reads the object first and requires **Undo anyway** if edited outside the app; **Confirm undo / Cancel**; refuses if the record belongs to another file. Undo never rewrites history — adds a `Reverted:` entry.
- Undoable in one click:

  | Tool | Undoable operations |
  |---|---|
  | Measures, columns | create, update, delete, rename, move |
  | Relationships | create, update, delete, rename |
  | Tables | update, rename only |
  | Calculation items | update only |
  | Everything else | recorded with snapshot where possible, "no auto-undo" (reason on hover) |

- Lists only changes that reached the model (failed attempts and data refreshes hidden but kept on disk).
- **Runtime guard audit log** expander (decision + outcome folded per call: When, Event, Tool, Status, ms, Rule, Reason).
- **Action Log**: paged log of everything the user did in the app (opened, previewed, applied, reset).
- Rollback snapshots capped at **50 per file**, oldest evicted.
- Writes are **self-confirming**: on empty server responses, the guard re-reads targets to verify create/update/delete/rename/move landed; partial batch failures recorded as failed/unconfirmed.

## 13. Model View (Model Map)

Self-contained, offline canvas on one fixed, non-scrolling stage:
- Automatic **fact / dimension / bridge / isolated ("NO REL")** classification and tiering.
- **Map and matrix** views; focus/fade; **search-to-locate**; **minimap**; navigation history (incl. **Alt+← / Alt+→**); pinned views; manual layout; legend.
- **Click a relationship line** for details.
- Provenance stamp: "Read from the live model at HH:MM:SS"; **↻ Refresh** hard-rebuilds the map.
- **+** on a field sends it to the Relationship Builder; drag field pairs onto each other.
- Built-in mini messenger (§16) that can propose and apply model changes with approval.

## 14. Relationship Builder & Precheck

Docked panel (doesn't dismiss on outside click):
- **From · many side** / **To · one side** slots, filled from the map or manual table + key-column pickers (multi-select for composite keys); **−** remove, **⇄ Swap sides**, **Clear**, **✕** close (selection kept).
- Metadata precheck findings (fail → warn → info → pass): self-relationship, key column count mismatch, data-type match / compatible-but-different / conflict, relationship already exists, second relationship between tables (would be inactive), indirect path exists, composite key.
- Detects an **existing relationship** → **Ask the agent about this relationship**.
- **Create relationship with the agent** (advisory ⚠ if a check fails) or **Scaffold surrogate key in Chat** for composite keys.
- Data-level metrics (key uniqueness, detected cardinality, unmatched rows, match rate) shown as offline because data queries are blocked by policy.

## 15. Health View

Locally computed (no LLM, no data queries) scorecard; auto date/time tables excluded.
- **Headline cards**: Defined tables, Documented, Formatted, Standards-clean (with %).
- **Standards adherence** bars (pass ≥90%, warn ≥60%, else fail): Table descriptions, Measure descriptions, Format strings, Naming standard, DAX standards.
- **Standards in force** card (rules summarized from the standards file); open-findings count by severity (high/medium/low/info); **↻ Rescan**.
- **Checks**: missing measure description (medium), missing format string (low), format-rule mismatch (medium), naming violations (medium), risky DAX patterns (medium), **Duplicate logic** (identical DAX), **Repeated logic** (shared sub-expressions ≥60 chars; flag at 2 measures, "extract" mandate at 3; max 5 findings), visible technical columns (low), hidden-field references (info), possibly unused hidden columns (info), many-to-many (high), bi-directional (medium), inactive relationships (info), missing table descriptions (low).
- **Category rail**: Measure descriptions, Table descriptions, Format strings, Naming standard, DAX standards, Model structure, Model bloat — each with a "Why this matters" brief.
- Per category: **Fix these with the agent (N)** bulk fix, **Ask for a read**, multi-row select → **Ignore N selected**, restore ignored findings.
- **Model bloat** sweep: unused measures / calculated columns / calculated tables, split into actionable vs advisory; bands **good** (<1%), **concerning** (<2%), **severe** (≥2%); blocks honestly if definitions or report usage can't be read; states permanent blind spots (RLS, dynamic format strings/KPIs/conditional formatting/bookmarks, other reports).
- **Exports**: Health Report (.md), per-category findings (.csv), Field usage (.md/.csv), Unused calculations (.csv), Full field usage (.csv); plus remediation checklist and model documentation generators.
- **Docked fix panel** (resizable, collapsible): asking the agent for a fix applies it **without a second approval** in this view (standards, snapshots and audit still run); warns before result-changing DAX rewrites; **Start over**.

## 16. Mini Messenger

AIM-style pop-up (Model view; Health uses a docked panel) with its own bounded thread per view — never touches the main chat:
- Expand/shrink, fresh conversation, minimize (conversation kept).
- **Proposed change** card with **Approve** / **Not now**.
- **Apply in Chat** bridge and **Prompt in Chat View** hand-off when the agent points to the main chat.

## 17. Settings

Dialog with collapsed sections:
- **Savings**: fallback cost per million tokens ($) + savings panel.
- **Standards**: edit the company standards (JSON) and the Studio standards (JSONC, comments preserved) in-app; validated on save; reloads standards and rebuilds the agent.
- **Safeguards** explanation card.
- **Tools – N/M Active**: per-MCP-tool toggles with status (Blocked, Required, Disabled, Waiting for connection, Read only, Full Model Access, Enabled – guarded, Enabled) and plain-language hover help; `connection_operations` is always required; disabling tools trims their schema tokens from every call.
- **Save settings / Cancel**.

## 18. Token, Cost & Cache Accounting

- Header token count and estimated cost; **Savings** breakdown: provider tokens, estimated cost (category-priced), estimated savings (provider prompt cache), model requests/failed, cached input tokens, app work avoided (~4 bytes/token heuristic), cached objects.
- Per-object cache list with hit counts, age, and **Refresh** from the live model.
- Read cache for agent tool calls with versioned invalidation on writes.
- Last Studio build usage; Studio schema-token benchmark.

## 19. Safety & Governance Model

- **Tool allowlist** (deny-by-default): 17 of Microsoft's tools at Tier 1 (connection, database, model, table, column, measure, relationship, partition, user hierarchy, calculation group, perspective, named expression, function, culture, object translation, calendar, query group). Transactions stay with the app (decision log row 28). **Excluded**: `dax_query_operations`, `trace_operations`, `security_role_operations` (unless Full Model Access).
- **Runtime guard**: every tool call inspected; local file/PBIP/TMDL/BIM access blocked; writes rejected unless approved; remote-URL masking in audit redaction.
- **Single choke point**: guard + pre-change snapshot + audit for every call.
- **Code-enforced approval gate**: setters refuse disallowed modes; accessors re-check policy.
- **Standards enforcement**: violating measure writes blocked; UDF rule findings are advisory only (never block).
- **Rollback snapshots** before every approved write.
- **Audit log** with paired decision/outcome events, `call_id`, `duration_ms`, status (`ok`, `failed`, `cache_hit`).
- **API keys in Windows Credential Manager**, never in files ([decision log row 5](decisions.md)).

## 20. Policy Files (Admin Customization)

| File | Purpose |
|---|---|
| Company standards | Example template: naming rules, required descriptions/format strings, approved calendar tables, risky-DAX patterns, technical-column patterns, `dax_reuse_rules` (`flag_at_occurrences` 2, `extract_at_occurrences` 3, `min_block_chars`, `max_findings`, UDF authoring rules: length cap, namespaced PascalCase name e.g. `Fn.ActiveSlicers`, PascalCase params, description, single purpose). |
| Guard overlay | **Tighten-only**: `extend` adds blocked terms/patterns/tools; `narrow` shrinks exemptions. Can never unblock built-ins; malformed file falls back to built-in. |
| Mode policy | `allowed_modes` (`auto_approve`, `studio_autonomy`, `full_access`), `force_read_only`, `disabled_features` (e.g. `["studio"]`). Refusals audited as `mode_blocked_by_policy` / `feature_blocked_by_policy`. Example presets: never_full_model_access, approval_always_required, auto_approve_editing_only, no_report_studio, strict_read_only_deployment. |
| Skills library | Model Skills (§10). |
| Studio standards | Report-authoring standards. |

Where they live, and who can change them: [brief §8.3](enterprise/enterprise-readiness-brief.md#83-policy-layering).

## 21. LLM Endpoint

- **One plugged-in endpoint, no fallback** ([ADR-0001](adr/0001-single-llm-endpoint-no-fallback.md)): Claude now; a ChatGPT version later, as an alternative endpoint, never a fallback ([ADR-0004](adr/0004-claude-first-chatgpt-later.md)). See the [endpoint spec](architecture/llm-endpoint.md).
- Task-scoped tool schemas per mode; app-local tools: Studio authoring, knowledge lookup, cached model index search.

## 22. Local Data Storage

| What | Notes |
|---|---|
| Chat transcripts | Up to 200 retained |
| Audit log | Paired decision and outcome events |
| Action log | Rotates at about 2 MB, one generation |
| Rollback snapshots | 50 per file, one folder per file |
| Settings | |
| API keys | Windows Credential Manager |

How each store is protected and how long it's kept: [brief §10](enterprise/enterprise-readiness-brief.md#10-data-at-rest-and-retention).

## 23. Support & Diagnostics

- **Report a problem** (Session History): builds a zip with both logs (this session), build version, every resolved config/policy path **and whether it exists**; API keys never included; **Include chat transcripts** opt-in (off by default); **Prepare report** → **Download (N KB)**.
- Shared session id across action and audit logs (shown in Session History).
- A troubleshooting guide: diagnosing failures, finding hung calls (a decision with no outcome).
- A read-only smoke test against a real Desktop: connect, list tables, read measures, verify paired audit events.

## 24. Configuration

- **The endpoint** comes from an endpoint profile ([spec](architecture/llm-endpoint.md)), with schemas and examples in [`config/`](../config/).
- **Policy** comes from the policy files (§20). Release builds never take policy paths from a user's environment variables ([brief §8.3](enterprise/enterprise-readiness-brief.md#83-policy-layering)).

## 25. Developer, Build & CI

- An offline test suite that needs no API key, network or Desktop.
- CI on Windows (workboard T-05), and a release workflow gated on the suite and a smoke test of the packaged app.
- Pinned dependencies, an SBOM, and an MIT license.

## 26. Known Hard Problems

What the design has to handle. The [test catalog](testing/README.md) shows which ones the spikes already cover.
- Full Model Access sends model data to the LLM provider by design.
- The guard governs MCP tool calls, not what the model says. Prompt injection through model metadata isn't solved by the guard, and the guard runs in the app's own process.
- One approval can produce several writes unless a proposal has a transaction boundary.
- A hung call needs a timeout, a watchdog and a cancel, or it can only be diagnosed afterwards from the audit pairs.
- An MCP tool error must not end the agent's turn, or the "call Help and retry" instruction can't fire.
- History and Undo need the Desktop bridge and a saved file path.
- Table create and delete aren't undoable in one click, and report-visual usage beyond the one open report isn't visible.
