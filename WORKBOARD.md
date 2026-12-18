# Workboard

One place to see what we do next, what broke, what we learned, and how we work. Decisions live in the [decision log](docs/decisions.md); this board links to it rather than copying it.

- **Current phase:** 3, interface MVP (phase 2 exited; minimum Desktop product path confirmed) ([delivery plan](docs/plan/delivery-plan.md#2-native-desktop-app-phases))
- **Last updated:** 2026-12-13 (T-43 pitch v3 Kokoro VO)

## How to use this board

- **Start of a session:** read [Tasks](#1-tasks), [Potholes](#4-potholes) and [Working rules](#5-working-rules).
- **During:** new work gets an ID and a priority before it starts ([R-01](#5-working-rules)).
- **End of a session:** update statuses, move finished work to Done, add any new potholes, run the checks, commit.

| Prefix | Meaning | | Priority | Meaning |
|---|---|---|---|---|
| T- | Task | | **P0** | Blocks other work. Do first. |
| B- | Bug | | **P1** | Needed for the current phase |
| PH- | Pothole (lesson learned) | | **P2** | Needed for the next phase, or reduces a known risk |
| R- | Working rule | | **P3** | Later |
| D- | Open question ([backlog](docs/brainstorm/open-questions.md)) | | | |

Status values: **Todo**, **Doing**, **Blocked**, **Done**, **Later**.

## 1. Tasks

### Now and next

**Focus (decision log rows 40 and 44):** a show-and-tell personal project, structured as a public demo. Enterprise-only tasks are parked as *Later: enterprise*; nothing built now may rule them out.

| ID | Task | Pri | Status | Needs | Links |
|---|---|---|---|---|---|
| T-27 | Ready the repo to go public as a demo (decision log row 44). **Landing README drafted** (what it is, status after Windows confirmation, offline run, screenshot placeholders). History rewrite already done on this private repo. **Left for owner:** flip this repo public vs a fresh public repo from a clean snapshot (not forced). Polished screenshots after UI polish | P1 | Done | Owner publish-venue choice; screenshots after UI polish | [Row 44](docs/decisions.md), [row 56](docs/decisions.md), [README](README.md) |
| T-34 | Rune workbench scaffold: tokens; band = chat (in front); takeover overlay; workflow stages Standards→Model→Code→History→Canvas→Health; Settings dialog | P1 | Done | | [Session](docs/brainstorm/sessions/2026-11-30-t34-rune-workbench.md), rows 57–59 |
| T-35 | Rune launch entry: ≥5s hover splash; greeting with Tutorial stub + open PBIP list; Launch session → workbench; demo open-project stand-ins + `list_open_projects` hook | P1 | Done | | [Session](docs/brainstorm/sessions/2026-12-01-t35-rune-launch-entry.md), row 60 |
| T-36 | Enforce Arcane CSS tokens: `tools/check_css_tokens.py` fails raw hex/rgb/hsl outside `interface/shared/tokens.css` unless allowlisted; History stage phone screenshots | P1 | Done | Stack after #23 | [Session](docs/brainstorm/sessions/2026-12-02-t36-css-token-check.md), row 76 |
| T-37 | History stage: Contoso Change Log, offline inspector tabs (Changes/Impact/Validation/Details), object versions; Code inspect History uses same ledger | P1 | Done | Stack after #24 | [Session](docs/brainstorm/sessions/2026-12-02-t37-history-stage.md), row 77 |
| T-38 | History live ledger: record Apply/toolbelt/undo-bridge with sources; durable `{data_root}/history/{file_key}/ledger.json` (cap 200); Contoso seed only when empty | P1 | Done | Stack after #25 | [Session](docs/brainstorm/sessions/2026-12-02-t38-history-live-ledger.md), row 79 |
| T-39 | Canvas Phase 1: center workspace (Blockout/Mockup/Blueprint) + design dock; validated design spec + `{data_root}/canvas/` persistence; manual blockout; deterministic prompt/blueprint; image-gen capability gate; approve/lock; no PBIP writes (workflow steps 1–5) | P1 | Done | | [Session](docs/brainstorm/sessions/2026-12-02-t39-canvas-phase1.md), row 82 |
| T-40 | Model Health dashboard: Contoso audit fixture + score/coverage engine; Health → Model Health instrument panel (callouts, categories + Ask Rune, recommendations, history, Report Center); AI Efficiency stays separate | P1 | Done | | [Session](docs/brainstorm/sessions/2026-12-02-t40-model-health.md), row 83 |
| T-41 | Split `workbench.ts` into stage modules (model / code+toolbelt / dock-chat / standards / health-efficiency) with no behavior change | P1 | Done | | [Session](docs/brainstorm/sessions/2026-12-03-workbench-stage-modules.md), row 89 |
| T-43 | First-draft pitch picture lock: silent Arcane motion graphic, no invented customers, logos, metrics, or certifications. Founder voice and talking-head plates are recorded later; v3 is Kokoro `af_heart` @ 0.94 | P2 | Done | Real address, real stories, and attestations before anyone treats it as a finished pitch | [Session](docs/brainstorm/sessions/2026-12-13-t43-pitch-v3-kokoro.md), rows 97–99 |
| T-42 | Live-only Desktop models: `--profile` ⇒ `--pbi real`; launch/header list from `ListLocalInstances`; honest empty/error + Refresh; Model/Code from live inventory; Contoso only for `--demo`/`--pbi fake` with Demo label; EULA refuse message | P1 | Done | Windows verify by owner | [Session](docs/brainstorm/sessions/2026-12-13-t42-live-only-desktop-models.md), row 91 |
| T-44 | Fun marketing video (general audience): Remotion 4.0.286 in `media-src/fun-video/`. v5 is real workbench footage (Playwright) with callouts; Kokoro af_heart @ 0.94; original music; versioned store mp4s. Independent of the enterprise pitch | P2 | Done | | [Session](docs/brainstorm/sessions/2026-12-13-t44-fun-video.md), rows 94–95 |
| T-03 | Tag every feature in the feature list as v1, later or cut | P1 | Todo | | [Feature list](docs/feature-list.md) |
| T-26 | Accessibility of the interface: keyboard and screen reader use of the chat page, the approval cards and the DAX editor. First an automated scan in the headless check (axe-core 4.14.0, dev-only, MPL-2.0), then a pass with Windows Narrator. Not part of the D-22 comparison: the approval card is our own component on either page | P2 | Todo | Your go-ahead to add axe-core as a dev-only dependency | [ADR-0006](docs/adr/0006-window-shell-and-chat-page.md) |
| T-16 | Vet keyless enterprise sign-in end to end: Entra ID through the Windows broker (MSAL) to a real Claude deployment in Microsoft Foundry, with the endpoint locked by machine policy | P2 | Later: enterprise | An Azure tenant with a Foundry Claude deployment, and admin rights for the app registration | [Brief §6.1](docs/enterprise/enterprise-readiness-brief.md#61-who-holds-the-keys) |
| T-05b | Live tier in CI with a federated pipeline identity (OIDC), so no person holds a key | P3 | Later | T-05 | [R-07](#5-working-rules) |
| T-07 | Confirm the license and support status of Microsoft's Power BI Modeling MCP server and the Desktop bridge CLI. Partly answered from the server's package (2026-11-27): generally available since 1.0.0; the package files say MIT, but use requires accepting a separate Microsoft license. Left: read that license's terms, find the support channel, check the bridge CLI | P2 | Later: enterprise | | [Brief §12](docs/enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution) |
| T-17 | Find out what Microsoft's MCP server sends to Microsoft, and whether it can be stopped: look for documentation or ask Microsoft, watch the server's network connections, and test whether it still works with outbound traffic blocked except localhost (v1 only uses the local Desktop engine) | P2 | Later: enterprise | The Windows machine | [D-24](docs/brainstorm/open-questions.md#d-24), [brief §7.1](docs/enterprise/enterprise-readiness-brief.md#71-outbound-connections) |
| T-20 | Cut the tool-definition cost (31,835 tokens per request at Tier 1). Caching is decided (row 30); add a live test that the real tool list reads from cache. Then measure: trimming the fields the server fills itself from write schemas, and loading heavy tools on demand (tool search). Every change goes through the policy and probe tests | P2 | Todo | ADR-0005 accepted | [Tool surface §1](docs/architecture/mcp-tool-surface.md#1-what-the-server-reports) |
| T-21 | Pin fastmcp's settings sources in the app. fastmcp reads `FASTMCP_*` variables and a `.env` file in the working directory, so the app sets `FASTMCP_ENV_FILE` and its own working folder | P2 | Todo | ADR-0005 accepted | [ADR-0005](docs/adr/0005-model-layer-pydantic-ai.md) |
| T-22 | Delete impact (decision log rows 27, 31 and 32). Find how the app lists, before approval, everything that references an object, for the "what this will break" notice on every delete. That includes the report pages whose visuals use it, read from the PBIP report definition (row 33). On the throwaway model, find out what the server's own cascade removes: only objects that exist solely for the deleted one, or calculations too. Find what Delete with `shouldCascadeDelete: false` does when dependents exist, and how the app can list both kinds before approval. Then design the approval card: what will break, the solely-dependent objects listed for information, and calculations with checkboxes | P2 | Todo | The Windows machine | [Tool surface §2](docs/architecture/mcp-tool-surface.md#2-what-the-tool-list-means-for-governance) |
| T-23 | Risky changes ask twice (decision log row 37). List which operations count as risky, from the operation classes: deletes and bulk changes are the first candidates. Then design the second in-app prompt, and the setting that skips it, which a machine policy can keep on | P2 | Todo | T-04 step 4 (the chat building blocks render the cards) | [D-25](docs/brainstorm/open-questions.md#d-25), [operation classes](docs/architecture/mcp-tool-surface.md#3-operation-classes-draft) |
| T-24 | Find what WebView2 connects to on its own, and whether the app can turn it off. Step 2 saw HTTPS from its processes in every run, to Microsoft addresses and to servers in the PC's internet provider's network, while the page loaded only local files. Map the addresses to host names (the Windows DNS cache, right after a run). Learn what each service does. Try WebView2's own settings and browser arguments for them, then rerun the socket check. Also explain the bound UDP socket seen once | P2 | Later: enterprise | The Windows machine | [Brief §7.1](docs/enterprise/enterprise-readiness-brief.md#71-outbound-connections), [step 2 results](spikes/window-shell/README.md#results) |
| T-25 | Keep Microsoft's server's view of the model current. Confirmed in step 3: it answers from a copy taken when it connected, so edits made in Desktop are invisible until the app reconnects (0.15 to 0.17 s, then a re-read). **Decided (row 54):** reconnect before every snapshot, undo, and impact read, via one `ConnectionHolder` in core. **Live:** product-path undo drift refuse when Desktop edited underneath (2026-11-30); full reconnect freshness matrix still optional | P1 | Done | | [Tool surface §6](docs/architecture/mcp-tool-surface.md#6-what-the-editors-reads-showed-t-04-step-3-2026-11-28-on-windows), [B-04](#3-bugs-and-fixes), [row 54](docs/decisions.md), [session](docs/brainstorm/sessions/2026-11-30-windows-desktop-confirmation.md) |
| T-08 | Pick the product and agent names. **Agent name: Rune** (workbench scaffold T-34). Product / window title still “PBI Companion” until D-03 closes | P2 | Doing | D-03 product name | [D-03](docs/brainstorm/open-questions.md#d-03), [T-34](#1-tasks) |
| T-10 | Decide whether to allow same-endpoint refusal fallback, using pilot data | P3 | Later | Pilot | [D-02](docs/brainstorm/open-questions.md#d-02) |
| T-11 | Strict tier: choose how the app detects a multi-session host | P3 | Later | T-04 | [ADR-0003](docs/adr/0003-deployment-tiers-and-file-storage.md) |
| T-13 | ChatGPT version: an OpenAI and Azure OpenAI adapter behind the same model interface, with its own validation | P3 | Later | Claude pilot results | [ADR-0004](docs/adr/0004-claude-first-chatgpt-later.md) |

### Done

| When | What | Where |
|---|---|---|
| 2026-12-13 | **T-43:** pitch v3 Kokoro `af_heart` @ 0.94, value-led VO, no stretch; v1/v2 files kept | [Session note](docs/brainstorm/sessions/2026-12-13-t43-pitch-v3-kokoro.md), row 99 |
| 2026-12-13 | **T-43:** pitch v2 narrated cut (Piper VO, 64 s / 32 s / square; GitHub CTA). v1 silent mp4s kept | [Session note](docs/brainstorm/sessions/2026-12-13-t43-pitch-v2-narration.md), rows 97–98 |
| 2026-12-13 | **T-43:** silent pitch picture lock (Arcane motion graphics, lab story, no music bed). Rendered files stay out of git | [Session note](docs/brainstorm/sessions/2026-12-13-t43-pitch-picture-lock.md), row 97 |
| 2026-12-13 | **T-44:** fun video v5 — real offline workbench footage, callouts only, no Contoso/demo language in the cut; v1–v4 kept | [Session note](docs/brainstorm/sessions/2026-12-13-t44-fun-video.md), row 95 |
| 2026-12-13 | **B-14 (round two):** header chrome collapses from container width + ResizeObserver fit (not viewport media alone); custom in-pill caret; overlap geometry tests | [Session note](docs/brainstorm/sessions/2026-12-13-b14-header-overlap-robust.md), row 93 |
| 2026-12-13 | **B-15:** Rune mascot PNGs — opaque silhouette interiors (no transparent robe holes on dark UI); dock/greet regenerated from fixed full | [Session note](docs/brainstorm/sessions/2026-12-13-b15-mascot-alpha.md), row 92 |
| 2026-12-13 | **T-42:** live-only Desktop model list — `--profile` implies real PBI; Contoso stand-ins only for demo/fake; Model/Code from live inventory | [Session note](docs/brainstorm/sessions/2026-12-13-t42-live-only-desktop-models.md), row 91 |
| 2026-12-06 | **B-14:** narrow workbench chrome — connected-file pill no longer overlaps stage nav; progressive label collapse | [Session note](docs/brainstorm/sessions/2026-12-06-b14-narrow-chrome.md), row 90 |
| 2026-12-03 | **T-41:** split `workbench.ts` into stage modules (model / code / dock-chat / standards / health-efficiency) — no behavior change | [Session note](docs/brainstorm/sessions/2026-12-03-workbench-stage-modules.md), row 89 |
| 2026-12-02 | **T-40:** Model Health Contoso instrument panel + Report Center (MD/JSON); AI Efficiency stays sibling | [Session note](docs/brainstorm/sessions/2026-12-02-t40-model-health.md), rows 83–86 |
| 2026-11-26 | Repo set up; Enterprise Readiness Brief v0.1; ADR-0001 (one endpoint, no fallback); endpoint contract and validator | [Session notes](docs/brainstorm/sessions/2026-11-26-kickoff.md) |
| 2026-11-27 | UI and hosting decisions (ADR-0002, ADR-0003); delivery plan; Open WebUI comparison; "Option B" renamed to "native desktop app" | [Session notes](docs/brainstorm/sessions/2026-11-27-ui-and-hosting.md) |
| 2026-11-27 | This workboard, CLAUDE.md, and the link checker in `tools/` | Decision log row 16 |
| 2026-11-27 | **T-01:** Claude now, a ChatGPT version later, never as a fallback | [ADR-0004](docs/adr/0004-claude-first-chatgpt-later.md), decision log row 17 |
| 2026-11-27 | Owner fields removed from tracking (one-person project) | Decision log row 18 |
| 2026-11-27 | Test catalog with run log, enforced by `tools/check_test_catalog.py`; first live test passed | [Test catalog](docs/testing/README.md), decision log row 21 |
| 2026-11-27 | Pydantic AI limit suite, offline: 46 of 46 pass, no walls; rule R-14 added | [Limit tests](spikes/pydantic-ai-limits/README.md), decision log rows 19-20 |
| 2026-11-28 | **T-02:** the model layer is decided: Pydantic AI on the official Claude SDK. ADR-0004 rule 4 is amended | [ADR-0005](docs/adr/0005-model-layer-pydantic-ai.md), decision log row 25 |
| 2026-11-28 | **T-19:** Token count. Microsoft's tool definitions are 31,835 tokens per request at Tier 1 and 35,278 at Tier 2, identical on both routes; caching cuts repeats to about 5 percent | [Tool surface §1](docs/architecture/mcp-tool-surface.md#1-what-the-server-reports) |
| 2026-11-28 | **T-18:** Packaging check on Windows. Both routes run frozen and Defender found no threats. Pydantic AI adds 8.5 MB (61.9 vs 53.4) and about 1.2 s of startup | [Packaging spike](spikes/packaging/README.md#results) |
| 2026-11-28 | **T-15:** Microsoft's real MCP server through Pydantic AI on Windows. The offline suite passes 46 of 46. Reads and refusals: 22 of 22. Governed writes: all passed. The server asked no confirmation of its own | [Tool surface](docs/architecture/mcp-tool-surface.md), [catalog](docs/testing/README.md) |
| 2026-11-28 | **T-14:** Pydantic AI limit tests. Offline: 49 of 49 on Linux, 46 of 46 on Windows. Live: 3 of 3 on Windows. No walls | [Limit tests](spikes/pydantic-ai-limits/README.md), [catalog](docs/testing/README.md) |
| 2026-11-27 | Brief corrected from Microsoft's MCP server package: usage data to Microsoft (§1, §7.1), its own audit log (§10, §11), GA status, license and launcher (§12), row limits (§4.2) | PH-11, decision log rows 22-23 |
| 2026-11-29 | **T-04:** the window-shell spike. pywebview passed all four pass/fail tests (row 39), and step 4 chose our own chat page over assistant-ui (row 43). The shell, the bridge, the page policy, the chat page and the editor are recorded in ADR-0006 | [ADR-0006](docs/adr/0006-window-shell-and-chat-page.md), [spike results](spikes/window-shell/README.md#results) |
| 2026-11-29 | The repo stands on its own: no names, paths or details of any earlier work, in any tracked file (decision log row 45). History rewrite later scrubbed older commits; publish venue still an owner choice (T-27 / row 56) | [Session notes](docs/brainstorm/sessions/2026-11-28-live-tier-passes.md#the-project-stands-on-its-own) |
| 2026-11-29 | **T-12 (first slice):** the core exists. The spike's governance, endpoint adapter and Power BI policy moved into `core/`, with prompt caching on every request (row 30), a pinned and quiet launch of Microsoft's server (rows 23 and 29), the session the window talks to (rows 36 and 38) and the contract-test rig. 77 offline tests. What's left is T-28 to T-30 | [core README](core/README.md), decision log row 46 |
| 2026-11-29 | **T-28:** endpoint profile from a file, key from Credential Manager (or `env:` for personal/dev), preflight capability card, and real mode instructions. 101 offline tests. Next: T-29 | [core README](core/README.md), [endpoint spec](docs/architecture/llm-endpoint.md) |
| 2026-11-29 | **T-05:** GitHub Actions runs the three repo checks, the core offline suite, and the window-shell offline suite on every push and PR. Cursor practices documented; PR automation prompt versioned for paste into the UI. Live/OIDC left as T-05b | [Workflow](.github/workflows/checks.yml), [cursor practices](docs/dev/cursor-practices.md), decision log row 47 |
| 2026-11-29 | **T-29:** the Contoso fake in Microsoft's real request shape moved into `core/rig/`; a scripted session runs end to end under `PowerBIGovernance` (106 offline tests) | [core README](core/README.md), decision log row 48 |
| 2026-11-29 | **T-31:** app shell. Chat and DAX editor in `interface/`; pywebview entry, Pusher and expose in `shell/`; window-first startup. 18 shell offline tests. Spike kept as evidence | [shell](shell/README.md), [interface](interface/README.md), decision log row 49 |
| 2026-11-29 | **T-30:** audit JSONL on disk with metadata redaction, durable snapshots (50 per file), and `Session.undo` (newer-first, drift, file binding). Phase 2 exit: propose → approve → write → undo. 124 offline tests | [core README](core/README.md), decision log row 51 |
| 2026-11-29 | **T-25:** reconnect policy decided and wired — before every snapshot, undo, and impact read (`ConnectionHolder` in core). Offline tests prove the hooks; live Desktop freshness still Windows | [connection.py](core/companion/powerbi/connection.py), decision log row 54 |
| 2026-11-29 | **T-30 Bugbot high (B-08–B-11):** per-call before-state, pending/failed/applied write lifecycle, undo reverse/mark/audit contract, protected 50-cap eviction. 136 offline tests | [Session note](docs/brainstorm/sessions/2026-11-29-t30-bugbot-high.md), decision log row 52 |
| 2026-11-29 | **T-32:** chat shell exposes `undo`; `build_session` wires durable `data_root` / `file_key` and `mcp` for reverse writes. 31 shell offline tests. History UI was still phase 4 at ship (later T-37/T-38); real MCP binary still Windows-only | [Session note](docs/brainstorm/sessions/2026-11-29-shell-undo-expose.md), decision log row 53 |
| 2026-11-29 | **T-33:** product chat Session selects Contoso fake or Microsoft's pinned MCP (`--pbi real`); soft Connect-on-start (miss keeps MCP up; send retries; Connect errors refuse cleanly); editor uses the same core launcher. 39 shell / 153 core offline tests. Starting the binary and Desktop proof remain Windows-only | [Session note](docs/brainstorm/sessions/2026-11-29-t33-product-mcp-wiring.md), decision log row 55 |
| 2026-11-30 | **Windows Desktop product confirmation:** product shell + live Claude + `--pbi real` against throwaway **Throwaway**; Approve Update Fact[Test Value 2]; `Session.undo` restored; drift refuse when Desktop set to 6. Unblocked by [#11](https://github.com/christian-hartsough/pbi-companion-app/pull/11)/[#12](https://github.com/christian-hartsough/pbi-companion-app/pull/12) snapshot Get fixes. Contoso/Throwaway only; no secrets | [Session note](docs/brainstorm/sessions/2026-11-30-windows-desktop-confirmation.md), [catalog](docs/testing/README.md) |
| 2026-11-30 | **T-27:** public landing README — what it is, status after Desktop confirmation, offline run, screenshot placeholders, owner publish-venue note (no forced migration). History rewrite already done | [README](README.md), decision log row 56, [Session note](docs/brainstorm/sessions/2026-11-30-t27-public-landing.md) |
| 2026-11-30 | **T-34 (scaffold):** Rune workbench — tokens; band (= chat) in front; takeover overlay; stages Standards→Model→Code→History→Canvas→Health; Settings dialog | [Session note](docs/brainstorm/sessions/2026-11-30-t34-rune-workbench.md), rows 57–59 |
| 2026-12-01 | **T-35 (scaffold):** Rune launch entry — ≥5s hover splash; greeting + Tutorial stub + demo open projects; Launch session → workbench; `list_open_projects` hook; Model searchable tables + relationship strip; updated mascot sheet | [Session note](docs/brainstorm/sessions/2026-12-01-t35-rune-launch-entry.md), rows 60–62 |
| 2026-12-01 | **T-35 (Code formula APIs):** Rune can set/highlight/apply the formula box from demo chat (`setCodeDraft`, `selectCodeRange`, `highlightCodeText`, `applyCodeCalc`); undo-coherent | [Session note](docs/brainstorm/sessions/2026-12-01-t35-rune-launch-entry.md), row 64 |
| 2026-12-01 | **T-35 (Rune dock chrome):** Permissions + Skills; Minimize → floating left-edge Rune; Full data access gates Current Result | [Session note](docs/brainstorm/sessions/2026-12-01-t35-rune-launch-entry.md), row 65 |
| 2026-12-01 | **T-35 (dock header compact):** Permissions/Skills/Expand/Minimize as icon+tooltip; single nowrap header row | [Session note](docs/brainstorm/sessions/2026-12-01-t35-rune-dock-header.md), row 69 |
| 2026-12-01 | **T-35 (Code mockup structure):** IM chat + formula rail/AI actions + inspector tabs + calc context; ice-cyan | [Session note](docs/brainstorm/sessions/2026-12-01-t35-code-mockup-structure.md), row 70 |
| 2026-12-01 | **T-35 (Code formula toolbelt):** Lucide vertical rail; local/hybrid/AI distinct handlers; `rune:tool-invocation` efficiency hooks; Comment Code quality rule | [Session note](docs/brainstorm/sessions/2026-12-01-t35-formula-toolbelt.md), row 71 |
| 2026-12-01 | **T-35 (workbench tweak pass):** chat thinking animation; polished R logo; Model pan/scroll/minimap/expand/click; unstick Review data model | [Session note](docs/brainstorm/sessions/2026-12-01-t35-workbench-tweak-pass.md), row 72 |
| 2026-12-01 | **T-35 (Expand takeover):** centered Rune + starter prompts; minimized float at 50% opacity | [Session note](docs/brainstorm/sessions/2026-12-01-t35-rune-launch-entry.md), row 66 |
| 2026-12-02 | **T-36:** CSS token gate (`check_css_tokens.py` + allowlist); workbench literals moved to `--rune-*`; History stage phone screenshots | [Session note](docs/brainstorm/sessions/2026-12-02-t36-css-token-check.md), row 76 |
| 2026-12-02 | **T-37:** History stage Change Log + offline inspector tabs + object versions (Contoso ledger) | [Session note](docs/brainstorm/sessions/2026-12-02-t37-history-stage.md), row 77 |
| 2026-12-02 | **T-38:** History live ledger + durable per-file store under data root (cap 200) | [Session note](docs/brainstorm/sessions/2026-12-02-t38-history-live-ledger.md), row 79 |
| 2026-12-02 | **B-12:** Reserve AI / dock suggestion chip prompts from New Calc bare-name binding | [Session note](docs/brainstorm/sessions/2026-12-02-b12-reserved-new-calc-chat.md), row 80 |
| 2026-12-02 | **AI Efficiency Phase 1:** usage types/pricing/ledger; Session `RUNE_USAGE`; chat footer + session cost; Health → AI Efficiency; toolbelt invocation ingest | [Session note](docs/brainstorm/sessions/2026-12-01-efficiency-phase1.md), row 81 |
| 2026-12-03 | **B-13:** honesty bugfix — Read only gates demo writes; Code History key follows open calc; Throwaway Contoso banner; Export PNG announces wireframe | [Session note](docs/brainstorm/sessions/2026-12-03-honesty-bugfix.md), row 87 |
| 2026-12-03 | **Docs cleanup:** Model Health fixture comment 82.5 (was 82.75); README no longer lists History chrome as Not done (T-37/T-38 landed); no `workbench.ts` split | [Session note](docs/brainstorm/sessions/2026-12-03-docs-cleanup-status.md), row 88 |
| 2026-12-02 | **T-39:** Canvas Phase 1 blockout workspace + gated generate | [Session note](docs/brainstorm/sessions/2026-12-02-t39-canvas-phase1.md), row 82 |

## 2. Decisions waiting

The details and recommendations are in the [backlog](docs/brainstorm/open-questions.md).

| Group | Items |
|---|---|
| **Blocking (P0):** decide now | None. [D-05](docs/brainstorm/open-questions.md#d-05) is decided by [ADR-0005](docs/adr/0005-model-layer-pydantic-ai.md) |
| **Answered by the spike** | [D-21](docs/brainstorm/open-questions.md#d-21) window shell · [D-22](docs/brainstorm/open-questions.md#d-22) chat building blocks · [D-11](docs/brainstorm/open-questions.md#d-11) packaging |
| **Proposed:** these become decisions unless overruled | [D-06](docs/brainstorm/open-questions.md#d-06) policy delivery · [D-07](docs/brainstorm/open-questions.md#d-07) split Full Model Access · [D-08](docs/brainstorm/open-questions.md#d-08) screenshots are data · [D-10](docs/brainstorm/open-questions.md#d-10) audit redaction · [D-17](docs/brainstorm/open-questions.md#d-17) preset model |
| **Needs research** | [D-12](docs/brainstorm/open-questions.md#d-12) sensitivity labels · [D-13](docs/brainstorm/open-questions.md#d-13) keyless first-party auth · [D-24](docs/brainstorm/open-questions.md#d-24) usage data from Microsoft's MCP server (T-17) |
| **Later** | [D-02](docs/brainstorm/open-questions.md#d-02) refusal fallback · [D-03](docs/brainstorm/open-questions.md#d-03) names · [D-09](docs/brainstorm/open-questions.md#d-09) transcripts at rest |

## 3. Bugs and fixes

Every bug records its root cause, not just the fix. If it could happen again, it also gets a pothole and a rule or test ([R-08](#5-working-rules)).

| ID | Found | Symptom | Root cause | Fix | Status |
|---|---|---|---|---|---|
| B-15 | 2026-12-13 | Chat empty-state / Expand takeover Rune (`rune-mascot-full.png`) showed dark UI through white hood/robe; dock + greet crops had the same holes | Background removal keyed light robe fills (and zeroed RGB on dock/greet hole pixels) so interior alpha was 0 while outlines stayed opaque | Flood-fill exterior from the border; keep outside transparent + AA fringe; set silhouette interiors opaque. Full kept existing white RGB. Dock/greet regenerated as head crops from the fixed full (pose-preserving inpaint was mottled). No CSS backing hack | Done |
| B-14 | 2026-12-06 / 2026-12-13 | Connected · file pill (caret) still met Standards at narrow / mid widths after #33; labels could remain while the pill jammed the column-gap | #33 collapsed only on **viewport** `@media`; danger zone just above 1140/1240 left Connected + stage labels on while the left `1fr` track filled (gap ≈ column-gap). Native `<select>` caret could paint past overflow; long names / Segoe / DPI made “window ~990” disagree with media queries | Container queries on `.rune-band` + ResizeObserver density classes from measured gap/truncation; `appearance:none` select + in-pill caret; keep `.dock-head` overflow visible | Done (this PR) |
| B-13 | 2026-12-03 | Read only / Auto approve looked real but Apply and demo writes still ran; Code inspect History stuck on Sales Amount; Throwaway Model showed Contoso star with no label; Export PNG silently saved a wireframe | Permission toggles only updated status copy; `openCodeCalc` never set `codeHistObjectKey`; Model has one Contoso fixture; `exportMockupPng` fell back without status | Gate demo writes on Read only + mutual-exclude Auto approve; sync History key on open/New Calc; Contoso-only banner for Throwaway; status before wireframe PNG fallback | Done |
| B-12 | 2026-12-02 | During New Calc, Improve/Explain/Optimize and dock suggestions became the calc name | `isReservedNewCalcChat` only skipped takeover starters; chip prompts matched the bare-name regex via `sendChatMessage` | Reserve suggestion + AI action prompts (constants + live chip attrs) and formula-toolbelt AI stems | Done |
| B-08 | 2026-11-29 | Concurrent writes could capture another call's before-state | `Governance.injected_before` was a shared mutable slot set and cleared around `take_snapshot` | Per-call `before` parameter into `take_snapshot`; production `call_tool` never writes the shared field | Done (this PR) |
| B-09 | 2026-11-29 | Timed-out or failed writes stayed `applied` and blocked undoing earlier overlaps | Snapshots were stored as `applied` before the MCP write; failure only audited | Undoable writes start `pending`; success → `applied`, failure/timeout → `failed`; `newer_blocking` skips `failed` | Done (this PR) |
| B-10 | 2026-11-29 | Undo could leave model, store, and audit disagreeing | Reverse MCP and `mark(reverted)` were not one success contract; non-raising error payloads could still mark reverted | Mark `reverted` only after observed successful reverse; error payloads fail closed; mark failure → `diverged` audit, refuse | Done (this PR) |
| B-11 | 2026-11-29 | Undo at the 50-cap could evict the change being reverted | Undo-of-undo `store.take` ran before reverse/`mark`, counting toward the cap | Defer informational undo snapshot until after `reverted`; protect in-flight ids; evict informational undos first | Done (this PR) |
| B-01 | 2026-11-27 | `validate_config.py` printed whole documents in some rejection messages | Validator messages for `not` rules echo the full instance | Messages shortened to one line | Done |
| B-07 | 2026-11-29 | Step 4's first Windows run passed its strict-page check with 555 blocked inline-handler reports on our page, where our control makes one, and with one blocked `eval` more than our control on assistant-ui | `nothing_else_blocked` checked that each kind of report was one our controls make, never how many, so any number of a known kind passed. Traced in headless Chromium: the browser reports an inline handler when it parses one, even into a document that never runs it, and our page's sanitizer parsed the reply on every frame it drew. The handler never ran. The extra `eval` is zod 4's feature check (`allowsEval`), which falls back when blocked | The check counts: on the strict page, exactly one report from each control, plus zod's one check on assistant-ui, named with its source; on the normal page, none. Tests prove one more fails. Our page shows raw HTML as text (decision log row 42), so its sanitizer has no handler left to parse. The headless check's sanitizer probe saves the evidence | Fixed and confirmed on Windows: our page's strict run made exactly one blocked-handler report, and assistant-ui's exactly the expected ones |
| B-06 | 2026-11-29 | `tools/check_links.py` would have approved a link that is broken on GitHub, for any heading with a file name such as `test_tool_governance.py` | It built anchors with underscores removed, treating them as emphasis marks. GitHub keeps them: github-slugger 2.0.0, which mirrors GitHub's anchors, gives `teststest_tool_governancepy` | Underscores stay in anchors. No existing heading used them for emphasis, and every link still resolves. Found while linking the new security checks index | Done |
| B-05 | 2026-11-28 | In step 3's first Windows run, autocomplete after `'Table'[` would have offered no columns, and the automatic run still passed | Microsoft's list replies don't name each column's or measure's table, so every column and measure landed under no table. The test built its cases from the names and silently dropped the column case when no table had columns. It didn't fail it | Columns and measures are listed one table at a time, taking the table from the request. Every suggestion context now always runs, and an empty one fails. The measuring script requires all four. Tests for both reply shapes. The rerun showed the real shape: lists grouped by table, of which the first parser kept only the largest (8 of 44 columns) | Fixed and confirmed on Windows: all 44 columns arrive, matching the tables' own counts, and the automatic column check on your model passed |
| B-04 | 2026-11-28 | Refresh from model never showed a measure you added in Desktop: eight refreshes, the same 15 measures | Both, it turned out. Microsoft's server answers from its own copy of the model, taken when it connected: in the rerun, the same connection read 16 measures and a reconnect read 17. And the first parser kept only the largest table's measures (B-05) | A refresh reads once on the same connection, then reconnects (0.15 to 0.17 s) and reads again, and records both counts. The page gets the second | Fixed and confirmed on Windows |
| B-03 | 2026-11-28 | On Windows, every step 2 window showed "File not found, ERR_FILE_NOT_FOUND" instead of the chat page | The page address carried its settings as a query string (`index.html?bridge=push...`). pywebview hands the address to WebView2 through .NET's `Uri` class, which treats `?` in a file address as part of the file name (Microsoft, [Changes to the System.Uri namespace in Version 2.0](https://technet.microsoft.com/en-us/library/ms229708(v=vs.90)), read 2026-11-28). Step 1's address had no `?`, so it worked. The Linux check in headless Chromium couldn't see it: no .NET there | The address carries no query string. Python sends the page its settings with `run_js` once the page reports ready. A test pins the rule, and `measure_step2.py` now stops after the first window if the page never loads | Fixed; Windows rerun pending |
| B-02 | 2026-11-27 | On Windows, `test_no_network_connections_except_the_endpoint` saw no connections at all, not even the endpoint's | It watched Python's `socket.connect` audit event. asyncio's default loop on Windows (the proactor) connects through `ConnectEx`, which raises none. | The test also records `sock_connect` on both asyncio loop families. Verified on Linux, including the new recorder on its own, then on Windows (46 of 46). | Done |

## 4. Potholes

Things that bit us, or nearly did, and the rule each one produced.

| ID | What happened | What we do now |
|---|---|---|
| PH-22 | Background removal on Rune mascot crops treated white robe fills as background, leaving transparent holes inside the silhouette (B-15). Dock/greet hole pixels also lost RGB (black under alpha 0), so alpha-only repair was not enough for those two. | After any mascot cutout, flood-fill from the image border and confirm deep-interior alpha is 255 on dark and light composites before shipping. Prefer regenerating small crops from a known-good full pose over inpainting black holes. Do not paper over bad alpha with a CSS backing plate ([R-18](#5-working-rules)). |
| PH-01 | Two different things were both called "Option B": the UI choice and option B of D-01. | Name things for what they are. Letters only label options inside one question ([R-04](#5-working-rules)). |
| PH-03 | tabulareditor.com didn't resolve from the cloud session, so vendor pages couldn't be read. | Fall back to search results and label the findings as unverified, or paste the page text into the chat. |
| PH-04 | "Fallback" meant three different things: another endpoint, another model on refusal, and a retry. | Define terms in the ADR. A retry is never a fallback ([ADR-0001](docs/adr/0001-single-llm-endpoint-no-fallback.md)). |
| PH-05 | Outside facts move fast (preview MCP servers, Open WebUI releases, model versions), and one claim from memory was wrong: WebView2 updates through Microsoft's own updater, not Windows Update. Again on 2026-11-27: our docs still called Microsoft's MCP server a public preview two months after it went GA. | Cite a source and a date. Re-check before building on it ([R-05](#5-working-rules)). |
| PH-06 | "No network port" was nearly overstated: pywebview starts its own file server when pages load from relative paths. | Prove claims with a test (the no-port smoke test, [R-07](#5-working-rules)). |
| PH-07 | PBIP projects in OneDrive or SharePoint sync folders break: locks, half-synced projects, no merge. | PBIP lives in git ([ADR-0003](docs/adr/0003-deployment-tiers-and-file-storage.md)). |
| PH-08 | The cloud session runs Linux. Power BI Desktop and WebView2 only run on Windows. | Windows-only work (the spike, Desktop testing) happens on the Windows machine. Keep the core testable on Linux. |
| PH-09 | T-02 got a recommendation (official SDKs) while half of Pydantic AI's column was still marked unverified. Filling it in changed the picture: Pydantic AI runs on the same SDKs. | No recommendation until every major variable is known and vetted ([R-14](#5-working-rules)). Settle close calls with a test (T-14). |
| PH-10 | The secure key form refused a Claude API key: credentials can't be saved as network secrets for Anthropic's own hosts, and the proxy never adds one to requests to api.anthropic.com. | A Claude API key goes in an environment variable (`ANTHROPIC_API_KEY`) in the environment's settings, where every session and command on that environment can read it. Prefer a dedicated key with a spend limit, removed when no longer needed. |
| PH-11 | The brief promised "no telemetry" but only counted our own code. Microsoft's MCP server, which the app runs, says it may send usage data to Microsoft. | A product claim covers every component the app ships or runs. Check each one's own documentation before making the claim ([R-05](#5-working-rules)). |
| PH-12 | The cloud session's safety check blocked running Microsoft's downloaded server binary. | Third-party programs run on the Windows machine, with your go-ahead. The cloud session only reads their packages and documentation (decision log row 22). |
| PH-13 | A "no other network connections" test was blind on Windows (B-02). It failed instead of passing only because it also required the endpoint connection to be seen. | Every test that proves something didn't happen also proves its watcher saw what must happen ([R-16](#5-working-rules)). |
| PH-14 | A copy-paste block in the setup steps mixed must-run commands with install-only-if-missing ones, so all of them ran (harmless upgrades of Git and Node). | Copy-paste blocks hold only commands to run. Conditional ones go in their own block, labeled with the condition. |
| PH-15 | "Back at the `PS C:\src\...>` prompt" was read as "go to `C:\src`", so the next command ran in the wrong folder. A masked key prompt also sat mid-block, where a paste would feed it the next line. | Every command block starts by changing to its folder by full path. A line that waits for input comes last in its block. |
| PH-16 | I pushed to the branch between the Windows machine's pull and its commit, so its push was rejected. | Commit steps for the Windows machine end with `git pull --rebase`, then `git push`. |
| PH-21 | A check that allowed "the kinds of report our controls make" passed 555 reports where we expected one (B-07). An allowance by kind lets any number of that kind through. | A check that allows something counts it. Each allowance names its source and its number, and a test proves one more fails. |
| PH-20 | Evidence behind two claims existed only in the cloud session's scratch folder: the headless browser checks ("passed offline") and the CopilotKit footprint numbers. A reviewer could read the claims but neither see nor rerun the evidence, and the CopilotKit call had no decision row. | Evidence goes in the repo with the claim: the script that produced it, its exact versions, and its saved results ([R-17](#5-working-rules)). |
| PH-19 | A test that built its cases from live data dropped a case when the data came back in an unexpected shape, and still passed (B-05). | A test that builds its cases from data lists the cases it must run, and fails when one can't run. |
| PH-18 | A page address with a query string worked in headless Chromium on Linux but not in pywebview on Windows (B-03): .NET's `Uri` sits between pywebview and WebView2. | Pages load from plain `file://` addresses, and settings reach the page through the bridge. Anything the Linux check can't see (.NET, WebView2, Windows timers) is named as not covered when reporting offline results. |
| PH-17 | pywebview's usual pattern, a `js_api` object, would have let the page reach the approval ledger. Its dispatcher walks attributes dot by dot with no check, and a leading underscore only hides a name from the page's list. | The page reaches Python only through plain functions passed to `window.expose()` (decision log row 36). The window-shell's `tests/test_page_bridge.py` proves it, with the object pattern as its positive control. |

## 5. Working rules

**Planning**
- **R-01** Work the task list top-down: finish P0 before starting P2. Anything new gets an ID and a priority before work starts.
- **R-02** One source of truth per topic. Tasks, bugs, potholes and rules live here. Decisions live in the [decision log](docs/decisions.md). Open questions live in the [backlog](docs/brainstorm/open-questions.md). Phases live in the [delivery plan](docs/plan/delivery-plan.md). Link to them; don't copy.

**Decisions**
- **R-03** A decision isn't made until it has a row in the decision log with a one-line "why". Big ones also get an ADR.
- **R-04** Name things for what they are ([PH-01](#4-potholes)).
- **R-14** Don't recommend anything until every major variable is known and vetted. List the variables first. If any is unknown or untested, say what's missing and how to vet it, instead of recommending ([PH-09](#4-potholes)).

**Facts and claims**
- **R-05** Claims about outside products carry a source and a date. Unverified claims are labeled as such ([PH-05](#4-potholes)).
- **R-07** If a rule can be checked by a script, write the check. Today that's `tools/validate_config.py`, `tools/check_links.py`, `tools/check_test_catalog.py`, `tools/check_css_tokens.py`, the core's suite, the window-shell offline suite, and the app-shell offline suite — all run in GitHub Actions on every push and PR ([`.github/workflows/checks.yml`](.github/workflows/checks.yml)). Rerun the core suite whenever the model layer or its versions change. The no-port smoke test comes later.

**Testing**
- **R-15** Every test is documented in the [test catalog](docs/testing/README.md): what it proves, the requirement it covers, and its latest result. `tools/check_test_catalog.py` enforces it.
- **R-16** A test that proves something didn't happen also checks that its watcher saw what must happen (a positive control). A blind watcher then fails the test instead of passing it ([PH-13](#4-potholes)).
- **R-17** Leave the story where a reviewer will look. Every choice gets a decision row with its why. Every check, including a security check, goes in the test catalog with what it proves. Every claim cites committed evidence: the script, its exact versions, and its saved results. Evidence only in a scratch folder doesn't count ([PH-20](#4-potholes)).

**Bugs**
- **R-08** Every bug gets a root cause, not just a fix. If it could happen again, add a pothole and a rule or test.

**Sessions**
- **R-09** **Start:** read the tasks, potholes and rules, plus the latest session note. **End:** update this board, add a session note if anything was decided, run the checks, then commit and push.
- **R-10** Keep the docs in sync. When a decision changes the brief, plan or spec, update them in the same commit.

**Safety and style**
- **R-11** Everything committed must be fit to publish: the repo is a public demo (decision log row 44). No secrets, real customer data or real model content, and none of an employer's internal details: internal paths, sites, systems or people. Examples use Contoso and `.example` domains.
- **R-12** The one-endpoint rule applies to tooling too: no example, script or test configures a fallback. The ChatGPT version is an alternative endpoint, never a fallback ([ADR-0004](docs/adr/0004-claude-first-chatgpt-later.md)).
- **R-13** DAX in the docs starts with the measure name (`Measure Name =`), so it pastes cleanly into Power BI.
- **R-18** Mascot (and other keyed) PNGs must keep a solid silhouette: after cutout, flood-fill from the border and prove deep-interior alpha is opaque on dark and light composites. Fix the asset; do not hide holes with a CSS backing plate ([PH-22](#4-potholes)).

**Checks to run before committing**

```text
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
python tools/check_css_tokens.py
```

When `core/` changed, also `cd core && python -m pytest`.

## 6. Session notes

- [2026-12-13: T-43 pitch v3 Kokoro](docs/brainstorm/sessions/2026-12-13-t43-pitch-v3-kokoro.md)
- [2026-12-13: T-43 pitch v2 narration](docs/brainstorm/sessions/2026-12-13-t43-pitch-v2-narration.md)
- [2026-12-13: T-43 pitch picture lock](docs/brainstorm/sessions/2026-12-13-t43-pitch-picture-lock.md)
- [2026-12-13: T-44 fun marketing video](docs/brainstorm/sessions/2026-12-13-t44-fun-video.md)
- [2026-12-13: B-15 mascot alpha holes](docs/brainstorm/sessions/2026-12-13-b15-mascot-alpha.md)
- [2026-12-13: T-42 live-only Desktop models](docs/brainstorm/sessions/2026-12-13-t42-live-only-desktop-models.md)
- [2026-12-02: T-38 History live ledger](docs/brainstorm/sessions/2026-12-02-t38-history-live-ledger.md)
- [2026-12-02: T-37 History stage](docs/brainstorm/sessions/2026-12-02-t37-history-stage.md)
- [2026-12-02: T-36 CSS token gate + History previews](docs/brainstorm/sessions/2026-12-02-t36-css-token-check.md)
- [2026-11-30: Windows Desktop product confirmation](docs/brainstorm/sessions/2026-11-30-windows-desktop-confirmation.md)
- [2026-11-29: T-33 product MCP wiring](docs/brainstorm/sessions/2026-11-29-t33-product-mcp-wiring.md)
- [2026-11-29: T-25 reconnect policy](docs/brainstorm/sessions/2026-11-29-t25-reconnect-policy.md)
- [2026-11-29: T-29 real-shape MCP fake in the rig](docs/brainstorm/sessions/2026-11-29-t29-real-mcp-rig.md)
- [2026-11-29: CI gates and Cursor practices](docs/brainstorm/sessions/2026-11-29-ci-and-cursor-practices.md)
- [2026-11-29: Core on main; T-28 endpoint profile and preflight](docs/brainstorm/sessions/2026-11-29-core-on-main-t28.md)
- [2026-11-28: The live tier passes on Windows](docs/brainstorm/sessions/2026-11-28-live-tier-passes.md)
- [2026-11-27: Interface architecture and hosting](docs/brainstorm/sessions/2026-11-27-ui-and-hosting.md)
- [2026-11-26: Kickoff](docs/brainstorm/sessions/2026-11-26-kickoff.md)
