# 2026-11-28: The live tier passes on Windows

- **Outcome:** workboard T-14 is done: no wall in Pydantic AI, offline or live. The [test catalog](../../testing/README.md) has every result.

## What ran

| Suite | Where | Result |
|---|---|---|
| Offline | Cloud session (Linux) | 49 of 49 |
| Offline | Windows machine | 46 of 46. The first run found the blind network watcher (B-02), fixed on 2026-11-27. The three quota cases came after this run. |
| Live, against the real Claude API | Windows machine | 3 of 3, once the test account had API credit |

## What the live run proved

- Real Claude accepts adaptive thinking and effort through Pydantic AI.
- A write the model chose to make paused for approval, didn't run before it, then ran exactly once.
- Prompt caching reads on the second request.
- A wrong key is reported as a sign-in failure.
- Out of credit is its own failure class, now pinned offline. The spec's failure table has a `quota_exhausted` row.

## Next

1. **T-15:** the read-only probe of Microsoft's real MCP server ([Windows checks](../../../spikes/pydantic-ai-limits/README.md#windows-checks), step 3). It needs the user's decision on Microsoft's license; [D-24](../open-questions.md#d-24) covers the usage data it may send.
2. **T-02:** once T-15 passes, record the model-layer ADR and amend ADR-0004.

## T-15, step 1: Microsoft's real server

The probe ran on Windows. Full findings and a draft operation classification are in [Microsoft's MCP server: its tools, and how we govern them](../../architecture/mcp-tool-surface.md).

- **The server:** 21 tools in both modes. `--readonly` changes nothing in the list, and the undocumented `--skip-confirmation` still starts it.
- **Operations are free text** in one `request` object per tool, so the guard classifies every operation itself. Unknown operations are refused [Proposed].
- **Things to govern** that the fake didn't show:
  - batch writes;
  - cascade deletes;
  - an implicit "last connection";
  - transactions;
  - query impersonation;
  - results returned as resources, with an `Inline` option.
- **Size:** the tool definitions come to about 91,000 characters, roughly 20,000 to 30,000 tokens per request. Prompt caching matters.
- **Pushing from Windows:** the push was rejected once because I had pushed in between (PH-16). Commit steps now end with `git pull --rebase`, then `git push`.

## T-15, step 2: built, not yet run on Windows

- **The policy for the real server** is now code: [`core/companion/powerbi/policy.py`](../../../core/companion/powerbi/policy.py) (then `harness/real_surface.py`, in the limit spike). It classifies all 233 operations the server lists; only `relationship.Find` stays unclassified on purpose. Four offline tests check it, and one of them reads the probe report, so a new operation can't slip through (53 of 53 on Linux).
- **Two rules were corrected** from the argument schemas:
  - A Delete cascades by default (`shouldCascadeDelete` defaults to true), so the guard refuses any Delete that doesn't turn it off.
  - Batches are all-or-nothing by default (`useTransaction`), so the guard refuses calls that turn that off.
- **Proposed:** the app, not the AI, opens and closes connections and owns transactions. That leaves 17 tools at Tier 1.
- **The step 2 probe** ([`probe_real_reads.py`](../../../spikes/pydantic-ai-limits/windows/probe_real_reads.py)) passes 21 of 21 against a stand-in shaped like the real server. On Windows it runs the server with `--readonly`, against the throwaway PBIP project, and uses Microsoft's own audit log as the witness.

## T-15, step 2: ran on Windows

- **20 of 21 against the throwaway PBIP project.**
  - Every safety check passed: 9 refusals, 2 hidden tools, and the declined change.
  - Microsoft's own audit log confirms that none of them reached the server.
  - The measure was unchanged.
- **The miss:** GetConnection needs a connection name, which Connect's reply doesn't give. The probe now takes its name from ListConnections and pins every call to it. It also reads once with each tool, so the audit log has a positive control per tool (R-16). Rerun pending.
- **Findings** ([tool-surface doc, section 4](../../architecture/mcp-tool-surface.md#4-what-step-2-showed-2026-11-28-on-windows)):
  - The server's errors are usable by the model, and they arrive as a retry prompt.
  - Query results reach the model as text in both forms.
  - The audit log records model, measure and query calls but not connection calls. It held no object names, query text or results.

## T-15, step 2 closed; step 3 built

- **Step 2 rerun: 22 of 22.** The app took its connection name from ListConnections, pinned every call to it, and read its own connection by name. Microsoft's log confirmed the database, measure, query and model calls; it doesn't record connection or transaction calls.
- **Step 3** ([`probe_real_writes.py`](../../../spikes/pydantic-ai-limits/windows/probe_real_writes.py)) runs five server sessions plus a final read-only check. Every path passes against a stand-in.
- **The one path a stand-in can't check:** the server asking its own question. The newest MCP protocol (2026-07-28) has no channel for a server to send a question back to the client, and the stand-in's library negotiates it. So the probe records which protocol version Microsoft's server negotiates.
- **Safety change to the plan:** the description edit runs on the probe's own measure, not on `Actual`. If an update wipes the fields it doesn't name, only the probe's copy is affected.

## T-15, step 3: governed writes passed

Five server sessions against the throwaway PBIP project, plus a final read-only check. Every check passed. Details are in [the tool-surface doc, section 5](../../architecture/mcp-tool-surface.md#5-what-step-3-showed-2026-11-28-on-windows).

- **Approved writes land, and approved deletes remove them.**
- **`--readonly` refuses writes when called,** with a clear message.
- **A bad batch applies nothing,** though its first item claims "Successfully created" before the rollback.
- **Updates are partial.**
- **Microsoft's server never asked its own confirmation.** That held with or without `--skip-confirmation`, and whether the client could answer or not. Our approval is the only gate, as designed. Proposed: drop the undocumented flag.
- **Microsoft's audit log covers writes too.** It records `ModifiedByPowerBIMCP` events with the tool and operation, and still no object names or DAX.
- **Left for T-15:** a packaged Windows build (size, antivirus), and the real token count of the tool definitions.

## The plan from here, in order

1. **T-18, the packaging check** (started): both model-layer routes as packaged Windows apps. The [packaging spike](../../../spikes/packaging/README.md) builds the Pydantic AI route and the official SDKs alone the same way, runs a smoke test in each, and asks Microsoft Defender to scan them. As Linux builds, both pass: 78.7 MB against 70.2 MB, so Pydantic AI adds about 8.5 MB and 0.9 s of startup there. Windows is next.
2. **T-19, the token count:** what Microsoft's tool definitions really cost per request.
3. **T-02, the decision record:** model layer, amending ADR-0004.

T-15 is done.

## T-18: packaging passed on Windows

- **Both routes run as packaged Windows apps.** Each listed Microsoft's 21 real tools over stdio, and the Pydantic AI app ran its governed turn.
- **Microsoft Defender found no threats** in either unsigned build, and real-time protection removed nothing.
- **Pydantic AI's cost:** 61.9 MB against 53.4 MB (8.5 MB more), and about 1.2 s more startup (3.7 s warm against 2.4 s).
- **Size:** Microsoft's server adds 40 MB, so the core comes to about 100 MB before the window shell.
- **Startup is the thing to watch.** The window can open first and load the model layer behind it (T-04).
- **Next on the plan: T-19,** the token count.

## T-19: the token count, ready to run

- **The script:** [`probe_token_count.py`](../../../spikes/pydantic-ai-limits/windows/probe_token_count.py) counts the tool definitions with Claude's own token counter.
  - It covers Tier 1 (17 tools), Tier 2 (20) and all 21.
  - It counts them as Microsoft writes them and as Pydantic AI sends them, plus each tool's share and the API's fixed tool preamble.
  - It reads the committed tool list, so the server and Desktop needn't run.
- **Cost:** token counting is free, with its own rate limit, and uses no caching (Anthropic's docs, read 2026-11-28).
- **Checked offline already:** Pydantic AI sends the definitions unchanged (the same keys; no schema or description altered), so the token cost is the same on either route. Pydantic AI marks the tool list for caching when `anthropic_cache_tool_definitions` is on.

## T-19 done; T-02 drafted as ADR-0005

- **The token count:** 31,835 tokens per request at Tier 1 (17 tools), 35,278 at Tier 2 and 35,549 for all 21, on Claude Opus 5.5.
  - It's identical on both routes. The API's tool preamble is about 286 of it, and `table_operations` alone is 3,817.
  - At Claude Opus 5.5 prices that's about $0.13 per request uncached. Cached, it's about $0.16 for a session's first request and $0.006 after, so caching the tool list is proposed. T-20 looks at further cuts.
- **Licenses:** the Pydantic AI route brings 13 more packages, all permissive (MIT, Apache-2.0, ISC, BSD).
- **Hardening:** fastmcp reads `FASTMCP_*` variables and a `.env` file in the working directory, so the app must pin both (T-21).
- **[ADR-0005](../../adr/0005-model-layer-pydantic-ai.md) drafted as Proposed:** Pydantic AI on the official Claude SDK. It amends ADR-0004 rule 4 and waits for your acceptance.

## Decided: the model layer

- **ADR-0005 accepted:** Pydantic AI on the official Claude SDK ([ADR-0005](../../adr/0005-model-layer-pydantic-ai.md), decision log row 25). D-05 is closed, and ADR-0004 rule 4 is amended.
- **T-12 reworded** to fit: set up the core's model layer per the ADR, promoting the governance package from the spike.
- **Five proposals from the real-server testing** were walked through; see the next section.

## Decided: the five rules from the real-server testing

Decision log rows 26 to 30, with your reasoning:

1. **Unclassified operations are refused.** We don't use new tools blindly; each is categorized and controlled on purpose first.
2. **No cascade delete without our approval.** The server never cascades on its own. Deleting an object with dependents goes through an approval card that lists each dependent with a checkbox, and anything you uncheck is kept. The mechanics are T-22: how to list dependents, what the server does when they exist, and dependents that can't survive their parent.
3. **Only the app manages connections and transactions,** so the AI sees 17 tools at Tier 1.
4. **The server starts with documented flags only.** `--skip-confirmation` is dropped, since it does nothing.
5. **The tool list is cached** on every request, along with the instructions.

## Cascade deletes refined, and the next task

- **Cascade deletes, refined** (decision log row 31):
  - Objects that exist only for the deleted one, like a relationship on a deleted column, go with it and are listed for information.
  - Calculations that reference it need your tick; unchecked ones are kept and flagged.
  - T-22 finds out what the server's own cascade removes, and how to list both kinds before approval.
- **T-04 before T-12.** The delivery plan already puts the spike (phase 1) before the core (phase 2), and the board now matches.
  - The spike decides how the window talks to the core, so it shapes T-12's command and event API.
  - The spike can run on the limit suite's proven harness.
  - Pydantic AI 2.76 ships an AG-UI adapter (an optional extra). The spike tests whether its events can reach the chat over the window's own channel instead of a local web server.

## New feature: deletes say what they will break

Decision log row 32. When the AI proposes deleting something that other calculations use, the approval card lists everything that references it and will stop working: measures, calculated columns and tables, calculation items and security filters. It's a notice, so you know before you approve. It's planned for the approval cards in phase 3, and T-22 works out how the app lists the references.

## Report pages on the delete card; signing deferred

- **Decision log row 33:** the delete approval card also names the report pages whose visuals use the object, read from the PBIP report definition. T-22 checks that the references can be found reliably.
- **Decision log row 34:** code signing (with your certificate or a standard commercial one) and a launch on a company-managed machine wait for hardening, phase 5. The shell spike's packaging test runs unsigned on your personal PC.
- **Checked for the shell spike** (PyPI, 2026-11-28):
  - pywebview 6.2.1 is from April 2026.
  - PyTauri's last release, 0.8.0, was September 2025. Its prebuilt wheels cover Python 3.13 on Windows, so no Rust is needed.

## T-04 started: pywebview first

- **Decision log row 35:** test pywebview first, and PyTauri only if pywebview fails a test. You'd rather not build on a toolset that may be abandoned; PyTauri has had no release since September 2025.
- **Step 1 is built** ([window-shell spike](../../../spikes/window-shell/README.md)): a bare window, measured from source and as a packaged app.
  - It checks how fast the window shows, and whether any port listens anywhere in its process tree. A deliberate listener runs first as the positive control.
  - It measures the JavaScript-to-Python bridge's speed while the model layer loads behind the window, and the packaged size with a Defender scan.
- **From pywebview's own source:** it starts a web server only for relative paths, and its JavaScript bridge uses WebView2's message channel. The interface must therefore load from `file://` as a classic-script bundle.

## T-04, step 1 passed

- **Tests 3 and 4 pass for pywebview:**
  - no listening port in any of seven runs, across the app and WebView2's six processes;
  - the packaged build (64.4 MB) launches, and Defender found no threats.
- **The window opens first:** it shows in 0.66 s warm, packaged. The model layer then loads behind it in 3.3 s while the page stays responsive (bridge round trips 1.5 ms typical, 81 ms worst) and drawing stays smooth.
- **Next: step 2,** streaming chat through our checkpoint, the approval card, and AG-UI over pywebview's bridge.

## T-04, step 2 built and checked offline

- **Built:** streaming chat through our checkpoint in a pywebview window ([spike](../../../spikes/window-shell/README.md#what-step-2-checks-and-how)).
  - A stand-in Claude streams at 50 words a second.
  - Events are AG-UI events from Pydantic AI's adapter, sent to the page by push (`run_js`) or pull (a waiting call).
  - The approval card answers with the fingerprint it showed.
- **Pass marks for test 1 were set before any run** (rule R-14), from web.dev's interaction mark and Chrome's long-frame mark. Each page freezes itself once, so the meters prove they can see a stall (rule R-16).
- **Found in pywebview's source:** its usual `js_api` object would have let the page reach the approval ledger. The page now gets plain exposed functions only (decision log row 36, PH-17), and a test proves it with pywebview's real dispatcher.
- **Offline results:** 9 of 9 new tests, and the limit suite at 60 of 60 with the AG-UI approval cases. The page, core and driver also ran in headless Chromium with a stand-in bridge; push, pull and strict-page runs all passed.
- **New open question [D-25](../open-questions.md#d-25):** should high-risk approvals also need a native Windows confirmation?
- **Next:** you run step 2 on Windows.

## D-25 decided: risky changes ask twice, in the app

- **Decision log row 37:** after the approval card, a risky change asks once more inside the app before it runs. A setting skips the second prompt if it becomes redundant; the approval card always stays.
- **Workboard T-23** lists the risky operations (deletes and bulk changes first) and designs the second prompt and its setting.
- **Step 2's run:** it ran on Windows, but the report hasn't reached the branch yet. Setting up GitHub Desktop may have switched branches or made a second copy of the repository.
- **The first Windows attempt never loaded the page** (workboard B-03). Every window showed ERR_FILE_NOT_FOUND: pywebview passes the address through .NET's `Uri`, which read the `?` before the page's settings as part of the file name. Fixed: a plain address, with the settings sent through the bridge. A test pins it, and the measuring script now stops after the first window if the page doesn't load (PH-18).

## T-04, step 2 passed on Windows

- **Test 1 passes for pywebview,** with both bridges, and test 3 holds ([results](../../../spikes/window-shell/README.md#results)):
  - while text streamed, frames stayed at the display's 144 Hz pace, with none over 50 ms in the automatic runs;
  - events arrived within about 2 ms; the bridge answered within about 2 ms;
  - your 126 inputs during streaming each reached the page within 7 ms, and the slowest showed its result in 136 ms;
  - one write per approval, none per decline.
- **The meters' controls worked:** the deliberate freezes showed up every time.
- **Network findings:**
  - Python's asyncio holds loopback TCP pairs on Windows. They're its own wake-up channel, and nothing listens.
  - WebView2 makes its own HTTPS connections to Microsoft and to servers in the internet provider's network. That's new workboard T-24.
- **Not yet proven:** the strict page policy was in force. The bridge worked under it, but the page had no control. Step 3 adds one.
- **Decided: the push bridge** (decision log row 38). Python sends events with `run_js`: it was faster at the worst moments and needs no eval-based answer path. Chat components for step 4 must take events pushed in this way (D-22).

## T-04, step 3 built and checked offline

- **Monaco, built for a page with no server:**
  - Monaco deprecated its plain-script build in 0.53, so its module build is bundled with esbuild into classic scripts. Exact versions, with a lock file: monaco-editor 0.57.0, esbuild 0.28.2.
  - The editor's worker starts from text, as a Blob worker, because a `file://` page can't start one from a file.
- **Your model's names, read by the app itself:**
  - The app finds the Desktop model, connects and pins the connection, as in T-15.
  - It lists tables, columns, measures and the model's functions with metadata reads only. Anything else is refused before the server sees it.
  - The page gets names, never expressions or descriptions.
- **Found in headless Chromium:** Monaco writes its own styles at run time. A page policy that blocks inline styles leaves the editor unstyled, so the strict page allows inline styles while keeping scripts strict. Its eval control proves the policy is in force.
- **Pass marks set before any run:** suggestions on screen within 100 ms (web.dev's RAIL mark), on your model and on a made-up 12,000-column model.
- **Offline results:** suggestions in about 11 ms, every context complete, typing smooth, on the normal and strict pages. 17 of 17 offline tests.
- **Next:** you run step 3 on Windows with the throwaway model open.

## T-04, step 3's first Windows run: two problems found

- **Passed on your model:**
  - the editor ran from `file://` with its worker;
  - suggestions were complete for tables, measures and functions, within 19 ms (10 ms at 12,000 columns);
  - typing stayed at full frame rate, and your hands-on typing peaked at 72 ms;
  - the strict page proved its policy in force;
  - no listening port.
- **B-05:** Microsoft's list replies don't name each column's or measure's table. The column context was skipped, and the test passed anyway (PH-19). Columns and measures are now listed per table, and every context must run.
- **B-04:** Refresh from model never showed the measure you added in Desktop: eight reads, the same 15 measures. The likely cause is that the server answers from a copy taken at connect. A refresh now reads on the same connection, then reconnects and reads again, recording both.
- **New task T-25:** keep the server's view of the model current, since stale metadata would make the delete notice and the AI's reads wrong.
- **Offline after the fixes:** 22 of 22 tests; the headless check passes with the column context running.
- **Next:** you rerun step 3 and add a measure in Desktop before clicking Refresh.

## Step 3's hands-on rerun: refresh fixed, the cause confirmed

- **Every check passed.** All 44 columns and every measure arrived with their tables.
- **Confirmed:** Microsoft's server answers from its own copy of the model, taken when it connected. After you added a measure in Desktop, the existing connection still read 16 measures, and a reconnect read 17. A reconnect costs 0.15 to 0.17 s.
- **The first run's other half:** the server groups its lists by table, and the first parser kept only the largest group, 8 of 44 columns. Both bugs together hid the new measure.
- **T-25 is confirmed and matters for governance.** Approval cards and the AI's reads need a current view, and an approved change could otherwise overwrite an edit made in Desktop since.
- **Left for test 2:** one automatic run with the column check on your model.

## Test 2 passes: pywebview is the shell

- **Step 3's automatic rerun passed on your model**, with every suggestion context including columns:
  - within 19 ms (95th percentile), and within 10 ms at 12,000 columns;
  - typing at full frame rate;
  - the strict page held;
  - no listening port.
- **Decision log row 39:** pywebview passed all four tests, so under row 35's rule PyTauri isn't tested. D-21 is decided.
- **Licenses, from the packages:** pywebview BSD 3-Clause. Monaco MIT, bundling DOMPurify (MPL-2.0 or Apache-2.0) and marked (MIT). esbuild MIT, as a build tool only. The brief's component table has them.
- **Next:** step 4, the chat building blocks (D-22), then the ADR for the shell and chat approach.

## 2026-11-29: the personal version first; step 4 built

- **Decision log row 40:** the personal version comes first. Enterprise-only work is parked as *Later: enterprise* on the workboard (T-07, T-16, T-17, T-24), and nothing built now may rule it out.
- **Step 4, CopilotKit set aside on footprint.** A minimal chat with each library, around a stand-in agent, with all network access blocked:
  - CopilotKit 1.88.0 took 685 packages and a 17.9 MB script, and its dependency Scarf reports installs by default;
  - assistant-ui took 111 packages and 1.4 MB;
  - both ran with no server and made no request.
- **Built:** assistant-ui with an AG-UI agent that runs in the page and talks to Python through our bridge, and our own page grown from step 2's. Both draw markdown and our approval card.
- **New check:** the stand-in writes a hostile line, as a prompt-injected reply might, and neither page may run it. A deliberate inline handler is the control.
- **Offline:** both pages passed every check, normal and strict.
  - Footprint: our page is 89 KB from 2 packages; assistant-ui is 1.5 MB from 155. Each needs 144 lines of its own code.
  - 24 of 24 tests.
- **Next:** you run `measure_step4.py` on Windows; then the D-22 choice.

## The development story, recorded where a reviewer looks

You asked whether three things were recorded: the CopilotKit logic, the headless browser checks, and the hostile-reply test. Partly.
- **The gaps:**
  - The reasoning was in the spike README and D-22, but the CopilotKit call had no decision row.
  - The comparison and the headless checks had run only from the cloud session's scratch folder.
  - The security brief didn't mention the hostile-reply test.
- **Now:**
  - **Decision log row 41** sets CopilotKit aside, with the why and its evidence.
  - **[`gate/`](../../../spikes/window-shell/gate/)** holds the footprint comparison as committed files, rerun with its results saved.
  - **[`headless_check.py`](../../../spikes/window-shell/headless_check.py)** holds the headless browser checks, rerun with their results saved: 9 of 9 runs passed every check. The spike README says what headless Chromium is, why we use it, and what it can't see.
  - **A security checks index** in the test catalog lists every safety check, what it guards against and its result. The brief's §8.2 links to it and describes the hostile-reply test.
- **Rule R-17 (PH-20):** every choice gets a decision row, every check a catalog entry, and every claim committed evidence. Scratch-only evidence doesn't count.

## Step 4's first Windows run: five of six, and a check that couldn't count

- **What passed:** every automatic run, on assistant-ui and on our own page, normal and strict, and our page's hands-on run. While text streamed, 95 percent of frames within 7 ms and none over 50 ms; delivery and bridge within 2.4 ms; approvals in about 100 ms. No listening port.
- **What didn't:** assistant-ui's hands-on run recorded one click, on Finish, about 11 seconds after the window opened. Nothing to judge, so it runs again.
- **What the strict runs hid (B-07):** 555 blocked inline-handler reports on our page and one blocked `eval` too many on assistant-ui. Both passed, because the check compared kinds of report, not counts.
  - The 555 came from our page's sanitizer. The browser reports a handler when it parses one, even in a document that never runs it. Nothing ran.
  - The extra `eval` is zod 4's feature check, brought in by assistant-ui's AG-UI packages. It falls back when blocked.
- **Fixed:**
  - The check counts, and names each allowed report with its source. Tests prove one more fails (PH-21).
  - **Decision log row 42:** replies show raw HTML as text, as assistant-ui's markdown already did; the sanitizer stays as a second layer.
  - Each page must show the hostile line as text, once per reply.
- **New evidence, committed:** the headless check now ends with the sanitizer probe, and runs a typed hands-on pass on each page. 11 of 11 runs passed; 39 of 39 offline tests.
- **Next:** you rerun `measure_step4.py` in full on Windows; then the D-22 choice and the ADR for the shell and chat approach.

## Step 4 passes on Windows; the D-22 recommendation

- **You kept decision log row 42:** replies show raw HTML as text.
- **The rerun passed every check on both pages,** the hands-on runs included: one hands-on window per page, ours first.
  - While text streamed, 95 percent of frames within 7.1 ms on both pages, with none over 50 ms.
  - Your slowest key press or click showed its result in 32 ms on each page.
  - B-07's fix held in WebView2: each strict page made exactly the expected blocked reports. Ours made one blocked handler, down from 555.
- **Recommended for D-22: our own page.** It matches assistant-ui on every check and on speed, with about the same code (152 lines against 144), but its script is 89 KB from 2 packages against 1.5 MB from 155. [ADR-0006](../../adr/0006-window-shell-and-chat-page.md) is drafted as Proposed: the shell, the bridge, the page policy, the chat page and the editor.
- **Not vetted: accessibility.** It can't change the pick, since the approval card is ours on either page. New task T-26 scans and tests it. Adding the scanner (axe-core, dev-only) was refused by this session's permission check, so it waits for your go-ahead.
- **Next:** your call on D-22. A yes accepts ADR-0006 and closes T-04; then T-12, the core's model layer.

## T-04 closed: our own chat page; the repo becomes a public demo

- **D-22 decided, decision log row 43:** the chat page is our own. [ADR-0006](../../adr/0006-window-shell-and-chat-page.md) is accepted, and T-04 is done.
- **Decision log row 44:** this is a show-and-tell personal project, and the repo is structured as a public demo. Enterprise use may come later, and comes second.
  - **R-11** now says everything committed must be fit to publish, including none of an employer's internal details.
  - **A first sweep** removed an internal location from the feature list. Older commits still hold it: task T-27.
  - **The repo is private today,** so nothing has been exposed.
- **Next:** T-12, the core's model layer, as the first product code, laid out for a public reader.

## The project stands on its own

- **Decision log row 45:** the project is standalone and personal. The feature list is your own ideas, no code comes from elsewhere, and the repo carries no names, paths or details of any earlier work.
- **What changed in the files:**
  - The feature list, now [`docs/feature-list.md`](../../feature-list.md), keeps every feature idea, minus earlier names, file paths, environment variables and build details. The agent is "the agent" until it has a name (D-03).
  - The security brief's status tags are now only **[Planned]** and **[Open]**. Its data-store table and supply-chain section describe this app's plans.
  - ADR-0002 is amended: the DAX editor and the model map are built fresh. ADR-0001's context explains provider fallback in general terms.
  - Rule R-06, pothole PH-02 and task T-06 are retired: they only applied to checking claims against earlier code.
  - The real-server probe calls its extra run "the undocumented flag". Its saved results use the same name; the values are unchanged.
- **Still in older commits:** the git history keeps the earlier text. T-27 chooses how the repo goes public: a fresh repo from a clean snapshot, or this one with its history rewritten.
- **Checks:** a sweep of every tracked file finds no earlier names or paths. 60 of 60 limit tests, and the three repo checks, pass.
- **Then, at your request:** T-09 and the Open WebUI comparison's interim guidance are dropped. Both were written for colleagues, so they tied the repo to work (row 45). The comparison now opens with the verdict: we considered Open WebUI and chose against building on it, because it can't reach each person's Power BI Desktop, and our safety controls would live in its code (decision log row 10).

## T-12: the core's first slice

You said to take a stab at it and review after. What I built, and the calls I made without asking:
- **Layout (decision log row 46):** a top-level [`core/`](../../../core/README.md) for the product's Python code. The spike's code moved there (git kept the history), and the spike's README stays as the record.
  - `companion/governance`: the checkpoint, the approval ledger and the audit log, split out of one spike file. `Governance` is now abstract: a policy supplies what counts as a read, a write or data, so the core can't run on an unclassified server.
  - `companion/powerbi`: Microsoft's operation policy (233 operations), and `server.py` for starting the server.
  - `companion/endpoint.py`, `agent.py`, `session.py`: the adapter, the wiring, and the window's conversation, promoted from the window-shell spike's chat core.
  - `rig/`: the fake Claude and fake Power BI servers, and the rig's own policy.
- **New in the core:**
  - Prompt caching on every request, with a five-minute cache marker on the tool list and the instructions (row 30), proved on the wire.
  - The server starts pinned and quiet (rows 23 and 29): documented flags only, no secrets in its environment, and it refuses to start until a person set the license variable. The app never sets it.
  - A session test over the real wire format: message, streamed events, a change that waits, an approval that writes once, a decline whose reason the model hears.
- **Checked:** 77 core tests pass (60 moved, 17 new); the window-shell's 39 tests, its headless run and the packaging smoke scripts still pass against the new layout. The Windows probes import the core and parse, but only you can run them against Desktop.
- **Left for later:** T-28 (the endpoint profile, the key from Credential Manager, the preflight, the real instructions), T-29 (the real-shaped fake of Microsoft's server in the rig) and T-30 (the snapshot and undo store, the audit log on disk).
- **For your review:** the package name `companion`; the abstract `Governance`; and that the Windows probes were edited without a Windows rerun.
