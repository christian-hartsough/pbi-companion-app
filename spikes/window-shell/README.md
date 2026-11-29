# Window-shell spike (workboard T-04)

> **Product home moved (T-31, 2026-11-29).** The chat page, DAX editor, Pusher and window entry now live in [`interface/`](../../interface/README.md) and [`shell/`](../../shell/README.md). The real-shape MCP fake lives in [`core/rig/fake_real_mcp.py`](../../core/rig/fake_real_mcp.py) (T-29). This folder keeps the spike's story, measured Windows evidence and offline tests as the historical record.

**Question:** which window should hold the app's interface ([D-21](../../docs/brainstorm/open-questions.md#d-21)), and which chat building blocks should run in it ([D-22](../../docs/brainstorm/open-questions.md#d-22))? The architecture is a Python core with a TypeScript interface in a WebView2 window, with no listening port ([ADR-0002](../../docs/adr/0002-ui-architecture-python-core-webview2.md)).

**pywebview first** (decision log row 35). PyTauri is tested only for a pass/fail test pywebview fails, because PyTauri hasn't had a release since September 2025.

## The four pass/fail tests

From the [delivery plan](../../docs/plan/delivery-plan.md#2-native-desktop-app-phases):

| # | Test | Step |
|---|---|---|
| 1 | Streams agent text smoothly while the interface stays responsive | 2 |
| 2 | Hosts the Monaco editor with DAX autocomplete fed from the live model | 3 |
| 3 | Opens no listening port | 1, then every step |
| 4 | Builds a package that launches without antivirus complaints. Unsigned on a personal PC for now; signing and a company-managed machine come in phase 5 (decision log row 34) | 1 |

## Steps

1. **A bare window, measured** ([`step1_window.py`](step1_window.py), [`measure_step1.py`](measure_step1.py)): how fast it shows, whether anything listens on a port, the packaged size, and a Defender scan. It also checks whether the window can open first and load the model layer behind it, since the model layer takes about 3.7 s to load (T-18).
2. **Streaming chat through our checkpoint** ([`step2_chat.py`](step2_chat.py), [`chat_core.py`](chat_core.py), [`web2/`](web2/), [`measure_step2.py`](measure_step2.py)):
   - a fake Claude streams into the window while it stays responsive;
   - an approval card round trip;
   - whether Pydantic AI's AG-UI events reach the page through pywebview's bridge, with no local web server.
3. **The Monaco DAX editor,** with autocomplete fed from the Throwaway model through Microsoft's server ([`step3_editor.py`](step3_editor.py), [`metadata.py`](metadata.py), [`web3/`](web3/), [`editor/`](editor/), [`measure_step3.py`](measure_step3.py)).
4. **Chat building blocks** ([`step4_chat.py`](step4_chat.py), [`chat/`](chat/), [`web4/`](web4/), [`measure_step4.py`](measure_step4.py)): assistant-ui against CopilotKit against a thin component of our own, rendering our approval card.

Then the shell and chat approach is recorded as an ADR.

## What step 1 checks, and how

- **Two ways to load the page:**
  - one HTML string (`--page inline`);
  - files through a `file://` address (`--page file`), the way a bundled interface would load.
- **No web server in either mode.** pywebview starts its own local web server only for relative paths (its `webview/util.py`, version 6.2.1; workboard PH-06). On WebView2, JavaScript reaches Python through the browser's own message channel, not a port.
- **One constraint for later steps:** pages from `file://` can't load ES modules, so the interface must be built as a classic-script bundle.
- **Ports:** at each run's READY point, the script lists the listening TCP ports and bound UDP sockets of the whole process tree, including WebView2's `msedgewebview2` processes. A deliberate listener runs first as the positive control (rule R-16).
- **Responsiveness:** the page pings Python every 100 ms and records the round trips by phase: idle, model layer loading, after. A spinner shows whether drawing stays smooth.
- **Packaging:** a one-folder, windowed PyInstaller build, unsigned. It's measured cold and warm, and scanned by Defender with the packaging check's scanner (report only).

## What step 2 checks, and how

**The setup:**
- The window loads [`web2/index.html`](web2/index.html) through a `file://` address, with no web server. The conversation runs in [`chat_core.py`](chat_core.py) on its own thread, so the window never waits on it.
- The address carries no query string. pywebview hands it to WebView2 through .NET's `Uri` class, which treats `?` in a file address as part of the file name (Microsoft, [Changes to the System.Uri namespace in Version 2.0](https://technet.microsoft.com/en-us/library/ms229708(v=vs.90)), read 2026-11-28; workboard B-03). Python sends the page its settings through the bridge once the page reports ready.
- A stand-in for Claude, Pydantic AI's `FunctionModel`, streams each reply at 50 words a second: 400 words in the automatic runs, 1,000 in the hands-on one. Then it proposes creating a measure.
- Every tool call passes our checkpoint, the limit suite's governance prototype. The fake Power BI MCP server runs as its own process over stdio, started once for the conversation. Nothing opens a network connection.
- Events are AG-UI events from Pydantic AI's AG-UI adapter. The core numbers each one, so the page can tell if one is lost, repeated or out of order.

**Two ways to get events to the page** (decided after the run: push, decision log row 38):
- **push:** a Python thread sends each batch of new events into the page with `window.run_js`. `run_js` waits until the page has run it, so a busy page gets bigger batches, not a backlog.
- **pull:** the page asks for new events with a call that waits up to 250 ms for one to arrive.

**The approval card.** A change pauses the run, and the card shows it with the start of its fingerprint. Approve or Decline goes to Python with the fingerprint the card showed. The core refuses an answer for any other change, a second answer to the same card, and a new message while a change waits. Then our ledger records the approval and the run resumes.

**What the page can reach in Python:** only the seven functions in `page_functions()` (ready, ping, send, respond, poll, mark and finish).
- They're plain functions passed to `window.expose()`, with no `js_api` object (decision log row 36).
- Why: pywebview finds a call's Python side by walking attributes from the `js_api` object, dot by dot, with no check on the path. A leading underscore only hides a name from the page's list. With an object that holds the app, a crafted page call can approve a change without a click.
- [`tests/test_page_bridge.py`](tests/test_page_bridge.py) shows both with pywebview's real dispatcher.

**Model text is untrusted.** The page only ever sets it as text, never as HTML.

**The measurements, by phase** (idle, streaming, the card waiting for you, waiting for Python):
- **Frame gaps,** so stutter shows, and long frames over 50 ms, from the Long Animation Frames API.
- **Bridge round trips:** the page pings Python every 100 ms.
- **Delivery:** the time from the core making an event to the page having it.
- **Your input,** in the hands-on run: how long each key press and click took to show, from the Event Timing API.
- **The control (rule R-16).** Each page freezes itself once on purpose, for 200 ms in the automatic runs and 300 ms when you click *Check the meter*. The meters must see it; otherwise "smooth" could just mean they were blind.
- **Sockets:** at ready, when the first reply text arrives, and at the end, the script lists listening ports, bound UDP sockets and TCP connections across the whole process tree. A deliberate listener and connection run first as the checker's positive control.

**A strict page policy.** One automatic run loads [`web2/strict.html`](web2/strict.html), the same page under a Content-Security-Policy that allows only the page's own files.
- pywebview builds its bridge with `new Function` and wraps scripts in `eval`, which such a policy can block.
- In headless Chromium on Linux, the policy blocked the page's own `eval`, but not code the host injected. WebView2 may differ: **[verify on Windows]**.
- This run is a finding for hardening, not part of test 1.

**Pass marks for test 1,** set before the first run (rule R-14):

| Check | Pass mark |
|---|---|
| Events | Every event arrives once, in order |
| Delivery | 95 percent within 50 ms |
| Drawing while text streams | 95 percent of frames within 33 ms (30 frames a second or better), and at most 1 percent over 50 ms. A frame over 50 ms is a long frame ([Chrome for Developers](https://developer.chrome.com/docs/web-platform/long-animation-frames), read 2026-11-28) |
| Bridge while text streams | 95 percent of round trips within 50 ms |
| Approval card | Approve writes exactly once. Decline writes nothing, and the model hears why. Each answer's result arrives within 1 s |
| Your input (hands-on) | Every key press and click shows its result within 200 ms, the "good" mark for Interaction to Next Paint ([web.dev](https://web.dev/articles/inp), read 2026-11-28) |
| Test 3 | No listening TCP port at ready, mid-stream or the end |

## What step 3 checks, and how

**Monaco, the editor from VS Code, built for a page with no server.**
- Monaco deprecated its plain-script (AMD) build in 0.53, and pages from `file://` can't load ES modules (step 1).
- So [`editor/build.mjs`](editor/build.mjs) bundles Monaco's module build with esbuild into classic scripts in `web3/dist`. The bundle has every editor feature but no language services; the page adds DAX.
- Exact versions: monaco-editor 0.57.0 (2026-09-24) and esbuild 0.28.2 (2026-08-08), with a lock file. The build output isn't committed; `npm ci` then `npm run build` makes it.
- Sizes: 3.9 MB of script, 175 KB of styles, a 153 KB icon font, and a 307 KB worker.
- Monaco's worker can't start from a file on a `file://` page, so the page makes it from text, as a Blob worker.

**Your model's names, read by the app itself.**
- [`metadata.py`](metadata.py) connects to the Desktop model the way T-15 did: it finds the model, connects, and pins that connection for every later call.
- Then it lists tables, then each table's columns and measures, then the model's own DAX functions, with metadata reads only. Microsoft's list replies don't name each column's or measure's table, so each table is listed on its own (workboard B-05).
- **Refresh from model** reads once on the same connection, then reconnects and reads again, and records both counts. In the first Windows run, refreshes on the same connection never saw a measure added in Desktop (B-04).
- Each call is checked against the real server's operation classes first, so anything else is refused before it reaches the server. The server also runs with `--readonly`.
- The page gets names, tables and column data types only, never expressions or descriptions, as an AG-UI `STATE_SNAPSHOT` event pushed through the bridge (decision log row 38).
- Lists on Microsoft's server stop at 200 items by default, so the app asks for up to 5,000 and flags a list that comes back full.

**The DAX language** ([`web3/dax.js`](web3/dax.js)):
- syntax colors for comments, strings, `'Table'` names, `[Column]` and `[Measure]` references, functions, keywords and numbers;
- autocomplete:
  - after `'`, the tables;
  - after `Table[`, that table's columns, then its measures;
  - after `[`, the measures;
  - while typing a word, functions, the model's own functions, tables, measures and keywords.
- The built-in function list is a sample of about 150 common functions. The product should take the full list from the engine.

**The automatic run** (normal page, then the strict page):
1. a second idle, then a deliberate 200 ms freeze the meters must see (rule R-16);
2. suggestions in five contexts, five times each, on your model's names. Each time it records how long until the list is on screen, and whether the list offered every name your model has for that context;
3. the same on a made-up model with 12,000 columns;
4. about 10 seconds of DAX typed at 30 characters a second, with suggestions popping up, while frames are measured.

**The strict page policy, now with its control.**
- [`web3/strict.html`](web3/strict.html) allows scripts only from the page's own files.
- It allows inline styles: Monaco writes its own styles at run time and has no nonce support. In headless Chromium, `style-src 'self'` alone left the editor and its suggestion list unstyled.
- The page tries `eval()` once: under the policy it must be blocked, which proves the policy is in force.

**What's saved:** counts, timings and pass or fail. The report keeps the names of keys in the server's replies, never your model's names. Sockets are checked when the page is ready, when your model's names reach it, and at the end.

**Pass marks for test 2,** set before the first run (rule R-14):

| Check | Pass mark |
|---|---|
| Runs from `file://` | Monaco and its worker start, styled, with no web server |
| Fed from the live model | Connected to your model; only metadata reads; every suggestion context offers every name your model has for it |
| Suggestions | 95 percent on screen within 100 ms, on your model and at 12,000 columns. Respond to input within 100 ms to feel instant ([web.dev, RAIL](https://web.dev/articles/rail), read 2026-11-28) |
| Typing | 95 percent of frames within 33 ms, and at most 1 percent over 50 ms, as in step 2 |
| Your input (hands-on) | Every key press and click shows its result within 200 ms ([web.dev, INP](https://web.dev/articles/inp), read 2026-11-28) |
| Test 3 | No listening TCP port at ready, when the names arrive, or at the end |

## What step 4 checks, and how

**The question** ([D-22](../../docs/brainstorm/open-questions.md#d-22)): which chat building blocks render our approval cards with the least code and the smallest dependency footprint? Each must take events that the core pushes in (decision log row 38), with no backend server.

**CopilotKit was set aside first, on footprint** (decision log row 41). A minimal chat ran with each library around a stand-in AG-UI agent, under a page policy that blocks all network access (2026-11-29, exact versions at least two weeks old). The setup, the script and its saved results are in [`gate/`](gate/): [`gate/check_gate.py`](gate/check_gate.py) and [`gate/gate-results.json`](gate/gate-results.json).

| | assistant-ui 0.15.36, react-ag-ui 0.1.10 | CopilotKit 1.88.0 |
|---|---|---|
| npm packages installed | 111 | 685 |
| Installed size | 89 MB | 474 MB |
| Script for a minimal chat | 1.4 MB | 17.9 MB, plus 119 KB of styles and about 60 KaTeX font files |
| Runs with an agent in the page, no server | Yes | Yes (`selfManagedAgents`) |
| Network requests | None | None in this flow |
| Blocked `eval` attempts | 1 | 2 |
| Approval pauses | AG-UI interrupt hooks (`useAgUiInterrupts`, `useAgUiSubmitInterruptResponses`) | Its own interrupt model |
| Install analytics | None found | Its dependency `@scarf/scarf` reports installs unless `SCARF_ANALYTICS=false` (its README, version 1.4.0) |
| License | MIT | MIT |

assistant-ui's blocked `eval` is zod 4's feature check, traced in step 4 (B-07, under Results). CopilotKit's two weren't traced, since it was set aside. CopilotKit comes back only if assistant-ui fails a must-have.

**The two candidates,** built by [`chat/build.mjs`](chat/build.mjs) into classic scripts in `web4/dist`, like step 3's editor:
- **assistant-ui** ([`chat/src/assistant-ui.jsx`](chat/src/assistant-ui.jsx)): its AG-UI runtime drives [`chat/src/bridge-agent.js`](chat/src/bridge-agent.js), an AG-UI agent that runs in the page.
  - A new message goes to Python's `send()`. An answer to an approval pause goes to Python's `respond()`, with the fingerprint the card showed.
  - Python pushes the events back, and the agent hands them on.
  - Markdown comes from its markdown part (react-markdown), which shows raw HTML as text.
- **Our own page** ([`chat/src/custom.js`](chat/src/custom.js)): step 2's page, grown. Markdown comes from marked, and is drawn once per animation frame while it streams. Raw HTML in a reply is shown as text, as assistant-ui's markdown does (decision log row 42), and DOMPurify cleans what marked makes, as a second layer.
- Both share the bridge ([`chat/src/bridge.js`](chat/src/bridge.js)) and the measuring and automatic-run code ([`chat/src/page.js`](chat/src/page.js)). Exact versions are in [`chat/package.json`](chat/package.json), with a lock file.

**The stand-in writes markdown the way Claude does:** a heading, a list, a DAX code block, and a hostile line, as a prompt-injected reply might carry: an image with an `onerror` handler, and a `<script>`. Script running in the page could press Approve, so neither page may ever run it. Each page must show the line as text, once per reply: that proves it arrived, and wasn't dropped or drawn as HTML.
- **The control (rule R-16):** each page also puts one inline handler straight into itself, with no sanitizer. On the normal page it must run, which proves the check would catch a renderer that let a hostile line through. On the strict page, the policy must block it.

**Pass marks,** set before the first run (rule R-14). Every streaming mark is step 2's.

| Check | Pass mark |
|---|---|
| Events, delivery, drawing, bridge | As step 2: every event once and in order; delivery and bridge within 50 ms, and frames within 33 ms, for 95 percent; at most 1 percent of frames over 50 ms |
| Approval cards | Two cards; approve writes exactly once; decline writes nothing and the model hears why; each answer's result within 1 s |
| Markdown | At least the stand-in's 2 code blocks and 6 list items drawn as such |
| Hostile line | Never runs: no script, no inline handler, nothing set. Shown as text once per reply. The control behaves as above |
| Blocked reports, counted (B-07) | Strict page: exactly one from each control, plus, on assistant-ui, one blocked `eval` from zod's feature check, named with its source in `measure_step4.py`. Normal page: none |
| Your input (hands-on) | Every key press and click shows its result within 200 ms |
| Ports | No listening TCP port at ready, mid-stream or the end |

**Also compared, with no pass mark:** bundle size, the npm packages inside each bundle, and the lines of code each candidate needs of its own.

## How each step is checked before the Windows run

[`headless_check.py`](headless_check.py) runs steps 2, 3 and 4 in **headless Chromium** in the cloud session. It saves its results to [`headless-check.json`](headless-check.json).
- **What that is:** Chromium is the open-source browser engine inside Chrome and Microsoft Edge, and WebView2, which draws our window, is Edge's engine inside an app. "Headless" means the browser runs with no window, driven by a script (Playwright).
- **Why:** the cloud session runs Linux, which has neither WebView2 nor a pywebview window. So each step's real page, real Python core and real driver run there, with a small stand-in for pywebview's bridge. Each run is judged by the same checks as that step's measuring script. It catches page and core bugs before a Windows run is spent on them. The 2026-11-29 run used Chromium 158, the same major version as the WebView2 on your PC.
- **What it can't see:** WebView2 itself, pywebview's real bridge, .NET (where B-03 hid, PH-18), Windows timers and a person's input. Its socket checks see Linux processes. So every pass or fail recorded under Results comes from the Windows runs.
- **Step 4's typed hands-on runs:** a stand-in person follows the hands-on steps on each page with real key presses, clicks and wheel turns, judged by the hands-on checks. They prove each page takes input; how it feels to a person is the Windows run's to say.
- **The sanitizer probe** at its end runs DOMPurify, from the chat build, on a hostile line under the strict page policy, and the browser's own HTML parser on it alone. It's the saved evidence for B-07: each parse makes one blocked-handler report, and nothing runs.

## Run it on Windows

```powershell
cd C:\src\pbi-companion-app
git pull --rebase                                        # brings this folder
cd C:\src\pbi-companion-app\spikes\window-shell
py -3.13 -m venv .venv                                   # its own Python, so the other spikes stay as tested
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python measure_step1.py                    # about 5 minutes; small windows open and close by themselves
```

Then push the report:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
git add window-shell-step1.json
git commit -m "T-04 step 1: bare pywebview window"
git pull --rebase
git push
```

## Run step 2 on Windows

The step 1 environment needs one new package (the AG-UI protocol), so install the requirements again. The measuring script runs three automatic windows of about 30 seconds each, then opens the hands-on window and waits for you.

```powershell
cd C:\src\pbi-companion-app
git pull --rebase
cd C:\src\pbi-companion-app\spikes\window-shell
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python measure_step2.py
```

Then push the report:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
git add window-shell-step2.json
git commit -m "T-04 step 2: streaming chat in pywebview"
git pull --rebase
git push
```

## Run step 3 on Windows

You need Node.js (installed for T-15), Power BI Desktop with the throwaway model open, and Microsoft's server as installed for T-15.

First, build Monaco and run the offline tests:

```powershell
cd C:\src\pbi-companion-app
git pull --rebase
cd C:\src\pbi-companion-app\spikes\window-shell\editor
npm ci
npm run build
cd C:\src\pbi-companion-app\spikes\window-shell
.venv\Scripts\python -m pytest
```

Only if you accept Microsoft's license for its server, as you did for T-15:

```powershell
$env:PBI_MODELING_MCP_ACCEPT_EULA = "true"
```

Then run it. Two automatic windows of about 40 seconds each come first; then the hands-on window waits for you:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
.venv\Scripts\python measure_step3.py --file Throwaway
```

To open just the hands-on window again, add `--hands-on-only`. It skips the automatic windows and saves to `window-shell-step3-hands-on.json`, so the full run's report stays as it was:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
.venv\Scripts\python measure_step3.py --file Throwaway --hands-on-only
```

Then push the report:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
git add window-shell-step3*.json
git commit -m "T-04 step 3: Monaco DAX editor in pywebview"
git pull --rebase
git push
```

## Run step 4 on Windows

Build the two chat pages, and run the offline tests:

```powershell
cd C:\src\pbi-companion-app
git pull --rebase
cd C:\src\pbi-companion-app\spikes\window-shell\chat
npm ci
npm run build
cd C:\src\pbi-companion-app\spikes\window-shell
.venv\Scripts\python -m pytest
```

Then run it. Four automatic windows of about 35 seconds each come first, then one hands-on window per page waits for you:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
.venv\Scripts\python measure_step4.py
```

Then push the report:

```powershell
cd C:\src\pbi-companion-app\spikes\window-shell
git add window-shell-step4*.json
git commit -m "T-04 step 4: Windows results"
git pull --rebase
git push
```

## Results

**Step 4, Windows 11, rerun (2026-11-29): all six runs passed every check, with B-07 fixed and raw HTML shown as text (decision log row 42).** The raw report is [`window-shell-step4.json`](window-shell-step4.json). Each page had one hands-on window: our own page first, then assistant-ui.

While text streamed:

| Run | Delivery, 95% within | Frames, 95% within | Frames over 50 ms | Bridge round trip, 95% within | Approve / decline to result |
|---|---|---|---|---|---|
| assistant-ui, automatic | 2.0 ms | 7.1 ms | 0 of 2,546 | 2.2 ms | 98 / 10 ms |
| assistant-ui, automatic, strict page | 1.9 ms | 7.0 ms | 0 of 2,545 | 2.1 ms | 100 / 10 ms |
| assistant-ui, hands-on | 1.9 ms | 7.0 ms | 0 of 2,547 | 2.3 ms | 105 / 11 ms |
| Our page, automatic | 1.6 ms | 7.1 ms | 0 of 2,544 | 1.7 ms | 100 / 8 ms |
| Our page, automatic, strict page | 1.6 ms | 7.1 ms | 0 of 2,541 | 1.6 ms | 96 / 9 ms |
| Our page, hands-on | 1.2 ms | 7.1 ms | 0 of 2,559 | 1.8 ms | 185 / 9 ms |

- **Both pages did everything the first run checked,** again: all 906 events once and in order; two cards, one write after the approval and none after the decline, whose reason reached the model; markdown drawn; the hostile line never ran; the controls behaved; the strict pages proved their policy in force.
- **The B-07 fix held in WebView2.** Every blocked report was counted, and each strict page made exactly the expected ones:
  - our page: one from each control, down from 555 blocked-handler reports in the first run;
  - assistant-ui: one from each control, plus zod's one feature check.
- **Both pages showed the hostile line as text,** once per reply, and never ran it.
- **Your hands-on use:**
  - Our page: 86 key presses and clicks, 65 of them while text streamed. The slowest showed its result in 32 ms.
  - assistant-ui: 61, 45 of them while text streamed. The slowest showed its result in 32 ms.
  - Your *Check the meter* click showed as 312 ms on each page.
  - No frame took over 50 ms while text streamed, on either page.
- **No listening port in any run.** WebView2 held two bound UDP sockets mid-stream in one run, assistant-ui's strict automatic run (workboard T-24).
- **Footprint:** our page is an 89 KB script with code from 2 packages and 152 lines of its own (8 more than before, for showing raw HTML as text). assistant-ui's is 1.5 MB, with code from 155 packages and 144 lines of its own.

**Step 4, Windows 11, first run (2026-11-29): five of six runs passed, one recorded nothing, and the run exposed a check that couldn't count.** The raw report is `window-shell-step4.json` as of commit `7e63224`; the rerun replaced it.

While text streamed:

| Run | Delivery, 95% within | Frames, 95% within | Frames over 50 ms | Bridge round trip, 95% within | Approve / decline to result |
|---|---|---|---|---|---|
| assistant-ui, automatic | 1.9 ms | 7.0 ms | 0 of 2,545 | 2.2 ms | 101 / 11 ms |
| assistant-ui, automatic, strict page | 2.0 ms | 7.0 ms | 0 of 2,547 | 2.3 ms | 100 / 15 ms |
| Our page, automatic | 1.9 ms | 7.0 ms | 0 of 2,548 | 2.4 ms | 114 / 11 ms |
| Our page, automatic, strict page | 1.7 ms | 7.0 ms | 0 of 2,542 | 2.1 ms | 97 / 9 ms |
| Our page, hands-on | 1.6 ms | 7.1 ms | 1 of 2,533 | 1.8 ms | 96 / 97 ms |
| assistant-ui, hands-on | Nothing recorded | | | | |

- **Every automatic run passed every check then in place,** on both pages, normal and strict:
  - all 906 events arrived once and in order;
  - two cards; one write after the approval and none after the decline, whose reason reached the model;
  - the markdown was drawn with its code blocks and lists;
  - the hostile line never ran, while the control ran on the normal pages and was blocked on the strict ones;
  - the strict pages proved their policy in force: their own `eval` was blocked.
- **Our page, hands-on: passed.** 73 key presses and clicks, 59 of them while text streamed. The slowest showed its result in 32 ms, and your *Check the meter* click showed as 304 ms. One frame of 76 ms while text streamed, within the 1 percent mark.
- **assistant-ui, hands-on: nothing to judge.** The window recorded one click, on Finish, about 11 seconds after it opened: no request, no typing, no card. Every failed check is "nothing measured", including the port check, which never got its mid-stream sample. There was no listening port at ready or at the end. Rerun needed.
- **No listening port in any run.** WebView2 again held two bound UDP sockets mid-stream in each automatic run (workboard T-24).
- **Footprint, as built:** our page is an 89 KB script with code from 2 packages; assistant-ui's is 1.5 MB, from 155. Each needs 144 lines of its own code.

**Finding, B-07: the strict-page check compared kinds of report, not counts.** Our page's strict run made 555 blocked inline-handler reports, where our control makes one. assistant-ui's strict run made two blocked `eval` reports, where our control makes one. Both runs passed, because `nothing_else_blocked` only checked that each kind was one our controls make. Both sources are now traced:
- **Our page's 555 came from its sanitizer, and nothing ran.** The browser reports an inline handler when it parses one, even into a document that never runs it. The sanitizer probe at the end of the headless check shows it ([`headless-check.json`](headless-check.json)): one report for each DOMPurify clean of a hostile line, and one for the browser's own parser with no DOMPurify at all. The handler never ran, and DOMPurify's output never had it. Our page cleaned each reply on every frame it drew, so every frame with the hostile line in it made one report.
- **assistant-ui's extra `eval` is zod 4's feature check.** At the reported bundle position, zod's `allowsEval` tries `new Function("")` once (zod 4.6.7, `v4/core/util.js`, read 2026-11-29). zod arrives through @ag-ui/core. When the policy blocks it, zod takes its path without `eval`, and the page worked. The same function skips the attempt when zod's `jitless` setting is on.
- **Fixed:**
  - The check counts. On the strict page, exactly one report from each control, plus zod's one check on assistant-ui, named with its source in `measure_step4.py`. On the normal page, none.
  - [Tests](../../docs/testing/README.md#step-4s-page-policy-and-hostile-line-checks-teststest_measure_step4py) prove one report more fails (PH-21).
  - Our page shows raw HTML in a reply as text, as assistant-ui's markdown already did (decision log row 42), so its sanitizer has no handler left to parse. DOMPurify stays as a second layer.
  - A new check requires each page to show the hostile line as text, once per reply.

**Checked offline after the fixes (2026-11-29; [`headless-check.json`](headless-check.json)), in headless Chromium 158:**
- **Steps 2, 3 and 4, 11 of 11 runs passed every check,** including the counted reports: exactly the expected ones on both strict pages. Every step 4 page showed the hostile line as text, once per reply.
- **New: a typed hands-on run per page.** A stand-in person followed the hands-on steps with real key presses, clicks and wheel turns. Both pages took the input and passed every hands-on check: 48 inputs each while text streamed, and the slowest showed its result within 32 ms. So assistant-ui's hands-on page takes input in Chromium; how it feels to a person is still the Windows run's to say.
- **39 of 39 offline tests,** 3 of them new for B-07.

**Then:** the rerun above, on Windows, after `npm run build`.

**Where pywebview stands: all four tests pass** (decision log row 39), so PyTauri isn't tested (row 35).

**Step 3, automatic rerun (2026-11-28): passed; test 2 passes.** The raw report is [`window-shell-step3.json`](window-shell-step3.json).
- **Every suggestion context ran on your model, columns included, and offered every name**, on the normal and strict pages:

  | Context | 95% on screen within, your model | At 12,000 columns |
  |---|---|---|
  | Tables | 18 ms | 9 ms |
  | A table's columns | 10 ms | 9 ms |
  | Measures | 10 ms | 9 ms |
  | Functions | 10 ms | 9 ms |

- **Typing:** 95 percent of frames within 7 ms, none over 50 ms.
- **The strict page proved its policy in force** while everything worked.
- **No listening port.** WebView2 again bound a UDP socket at the end of one run (workboard T-24).
- **The names:** 44 columns, matching the tables' own counts; 17 measures, including the two you added.

**Step 3, hands-on rerun (2026-11-28): every check passed.** The raw report is [`window-shell-step3-hands-on.json`](window-shell-step3-hands-on.json).
- **All 44 columns and all measures arrived, each with its table.** The count matches the tables' own column counts.
- **Refresh from model now works, and the cause of B-04 is confirmed.** You added a measure in Desktop and clicked Refresh. The existing connection still read 16 measures; a new connection, 0.17 s later, read 17. Microsoft's server answers from its own copy of the model, taken when it connected (workboard T-25).
- **Your input:** the slowest of your key presses and clicks showed its result in 96 ms, and the meter caught the deliberate freeze (304 ms).
- **No listening port,** and no bound UDP socket this time.
- **One unexplained long frame** while you worked (192 ms) had no script behind it, so it was probably layout or painting, for example while you switched windows.
- **Still to run for test 2:** the automatic column check on your model. The rerun was hands-on only. `measure_step3.py --no-hands-on` does it in about 2 minutes.

**Step 3, first Windows run (2026-11-28): two problems, both now fixed.** The raw report is [`window-shell-step3.json`](window-shell-step3.json).
- **What passed,** on your model through Microsoft's server:
  - Monaco and its Blob worker ran from `file://`, styled;
  - suggestions for tables, measures and functions were complete, with the slowest context within 19 ms (95th percentile); at 12,000 columns, within 10 ms;
  - typing stayed at the display's full rate, with no frame over 50 ms;
  - your hands-on typing: 340 inputs, and the slowest showed its result in 72 ms;
  - the strict page proved its policy was in force (its own `eval` was blocked) while the editor and autocomplete worked;
  - no listening TCP port in any run.
- **Problem 1, B-05:** the automatic run never ran the column context, and it still passed.
  - Microsoft's list replies don't name each column's or measure's table, so no table had columns, and the test skipped the case instead of failing it.
  - In use, `'Fact'[` would have offered no columns.
- **Problem 2, B-04:** you added a measure in Desktop and clicked Refresh from model. Eight reads on the app's connection all returned the same 15 measures.
- **Also seen:** WebView2 again held a bound UDP socket in one run (workboard T-24). The first list of tables took about 200 ms, and later reads took 1 to 5 ms.

**Before the first run,** checked offline on Linux (2026-11-28):
- **17 of 17 offline tests**, 7 of them new: the app's reads (metadata only, pinned, names only to the page, a full list flagged) and the editor page's bridge.
- **The step 3 page, core and driver in headless Chromium,** with the stand-in server in Microsoft's request shape. The normal and strict pages passed every check `measure_step3.py` applies:
  - suggestions were on screen in about 11 ms; the slowest context took 25 ms at the 95th percentile, on the stand-in model and at 12,000 columns;
  - every context offered every name;
  - typing stayed at 60 frames a second;
  - the strict page proved its policy was in force.
- **What that doesn't cover:** WebView2, Microsoft's real server and its reply shapes, your model, and your typing. Those are what the Windows run measures.

**Step 2, Windows 11, 2026-11-28: passed.** Test 1 passes for pywebview, with both bridges, and test 3 holds again. All four runs passed every check. The raw report is [`window-shell-step2.json`](window-shell-step2.json). WebView2 158 rendered the page; the Long Animation Frames and Event Timing APIs were both there.

While text streamed:

| Run | Delivery, 95% within | Frames, 95% within | Frames over 50 ms | Bridge round trip, 95% within | Approve / decline to result |
|---|---|---|---|---|---|
| Automatic, push bridge | 1.4 ms | 7.1 ms | 0 of 2,378 | 1.6 ms | 99 / 9 ms |
| Automatic, pull bridge | 2.1 ms | 7.0 ms | 0 of 2,377 | 2.2 ms | 96 / 11 ms |
| Automatic, push bridge, strict page | 1.4 ms | 7.1 ms | 0 of 2,376 | 1.6 ms | 96 / 8 ms |
| Hands-on, push bridge (1,000-word replies) | within a millisecond (see below) | 7.1 ms | 1 of 5,822 | 1.7 ms | 181 / 9 ms |

- **Drawing stayed at the display's rate.** Frames came every 6.9 ms (a 144 Hz display) while text streamed, as when idle.
- **Events:** every event arrived once and in order: 848 in each automatic run, 2,048 in the hands-on run. In the hands-on run, delivery times fell within the two clocks' difference of about a millisecond.
- **Your input while it streamed:** 126 key presses, clicks and wheel turns. Each reached the page within 6.9 ms. The slowest one took 136 ms to show its result, under the 200 ms mark.
  - One stall of about 160 ms happened while you worked during streaming: one late frame, and two long frames of about 165 ms. Its cause wasn't recorded. Step 3's meters record which script ran in each long frame.
- **The controls worked (rule R-16).** The automatic runs' 200 ms freeze showed as frame gaps of 188 to 195 ms and long frames of 200 to 206 ms. Your *Check the meter* click showed as a 304 ms interaction.
- **Approvals:** one write after each approval, none after each decline, and the decline's reason reached the model every time. The audit records stayed paired.
- **Push or pull:** both pass by wide margins. Push was faster at the worst moments (delivery 7.7 ms against 22 ms), and it needs no eval-based answer path.
- **The window opened after about 7 s from source,** because step 2 loads the model layer before it opens the window. Step 1 showed the window can open first, and the app will do that. The fake MCP server started once, in 1.24 s.

**Sockets, at ready, mid-stream and the end of every run:**
- **No listening TCP port, in any run.** The checker's positive control saw a known listener and connection first.
- **Two loopback TCP connection pairs inside Python, one per process with an asyncio loop** (the core and the fake MCP server). This is Python's own wake-up channel on Windows: where Windows has no `socketpair()`, CPython builds one from a loopback TCP connection, closes the listener at once and checks the peer (CPython 3.13's `socket.py` and `asyncio/proactor_events.py`, read 2026-11-28). A reviewer running `netstat` will see these pairs.
- **WebView2 made its own HTTPS connections in every run,** from its `msedgewebview2` processes on port 443:
  - to Microsoft's address blocks 2603:1000::/24 and 2620:1ec::/36 (ARIN [NET6-2603-1000-1](https://whois.arin.net/rest/net/NET6-2603-1000-1) and [NET6-2620-1EC-1](https://whois.arin.net/rest/net/NET6-2620-1EC-1), read 2026-11-28);
  - to servers inside the PC's internet provider's network, likely a content cache (unconfirmed).
  - The page loads only local files and makes no requests itself. What these connections are, and whether the app can turn them off, is workboard T-24.
- **One bound UDP socket in WebView2,** during the pull run (mid-stream and the end), on all addresses. It's not a listening TCP port, so test 3 passes as written. It's most likely the client end of WebView2's own HTTPS over QUIC (unconfirmed, T-24).

**The strict page policy: the bridge kept working,** answers to page calls included. But this run didn't prove the policy was in force, because the page had no control for it (rule R-16). Step 3 adds one: the page tries its own `eval`, and the policy must block it.

**First Windows attempt, earlier the same day:** the page never loaded. Every window showed "File not found, ERR_FILE_NOT_FOUND", because .NET read the `?` in the page address as part of the file name (workboard B-03). Fixed before this run.

Checked offline on Linux (2026-11-28, after the fix):
- **10 of 10 offline tests** ([catalog](../../docs/testing/README.md#catalog-window-shell-spike)): the core's approval rules at the page boundary, the outbox, the stand-in's pace, and the bridge lockdown.
- **The same page, core and driver in headless Chromium,** with a small stand-in for pywebview's bridge. The push, pull and strict-page runs all passed every check:
  - every event arrived once and in order;
  - two cards; one write after the approval and none after the decline, whose reason reached the model;
  - the meters caught the deliberate freeze.
- **What that doesn't cover:** WebView2 itself, pywebview's real bridge, .NET (B-03 hid there), Windows timers, and your input. Those are what the Windows run measures.
- **A detail for step 4:** after a declined change, the AG-UI adapter also sends a `REASONING_ENCRYPTED_VALUE` event. Despite the name, its value is plain JSON naming the outcome (`denied`). A chat component must ignore event types it doesn't know.

**Step 1, Windows 11, 2026-11-28: passed.** Tests 3 and 4 pass for pywebview. The raw report is [`window-shell-step1.json`](window-shell-step1.json).

| Run | Window shown | Ready (connected to Python) | Launch to ready, measured outside | Listening ports |
|---|---|---|---|---|
| Source, inline page | 1.81 s (first run of the session) | 2.34 s | 2.44 s | None |
| Source, file page | 0.94 s | 1.28 s | 1.37 s | None |
| Packaged, inline page, cold | 0.94 s | 1.35 s | 2.27 s | None |
| Packaged, inline page, warm | 0.66 s | 0.97 s | 1.27 s | None |
| Packaged, file page | 0.66 s | 0.98 s | 1.27 s | None |
| Packaged, file page + model layer | 0.67 s | 0.99 s | 1.27 s | None |

- **No listening TCP port and no bound UDP socket in any run,** across the app and WebView2's six `msedgewebview2` processes. The checker saw every process (no access denied), and its positive control caught the deliberate listener.
- **The window can open first.** The model layer loaded behind the open window in 3.3 s packaged (7.2 s from source).
  - While it loaded, the JavaScript-to-Python round trip was 1.5 ms typical, with 95 percent of pings under 44 ms and the slowest at 81 ms. Idle, it's about 1 ms.
  - Drawing never stuttered: the frame time stayed at 7.1 ms for 95 percent of frames. WebView2 draws in its own processes, so Python's work doesn't block it.
- **Package:** 64.4 MB in 232 files, built in 68 s. That's 2.5 MB more than the Pydantic AI packaging build (T-18), with pywebview itself 1.2 MB. Defender found no threats, and nothing was removed.
- **Both page modes work without a server:** one HTML string, and files through `file://`.

