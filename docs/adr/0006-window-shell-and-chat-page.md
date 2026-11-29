# 0006. Window shell and chat page: pywebview, a push bridge, and a chat page of our own

- **Status:** Proposed. The shell is decided (decision log row 39); the chat page waits for your call on [D-22](../brainstorm/open-questions.md#d-22).
- **Date:** 2026-11-29
- **Related:** [ADR-0002](0002-ui-architecture-python-core-webview2.md) · open questions [D-21](../brainstorm/open-questions.md#d-21), [D-22](../brainstorm/open-questions.md#d-22) · decision log rows 35, 36, 38, 39, 41 and 42 · [the window-shell spike](../../spikes/window-shell/README.md) · workboard T-24, T-26

## Context

[ADR-0002](0002-ui-architecture-python-core-webview2.md) split the app into a Python core and a TypeScript interface in a WebView2 window, and left two choices to a time-boxed spike: the window shell ([D-21](../brainstorm/open-questions.md#d-21)) and the chat building blocks ([D-22](../brainstorm/open-questions.md#d-22)).

The spike (workboard T-04) ran four steps on Windows 11 on 2026-11-28 and 2026-11-29. Each step had pass marks set before its first run, controls that prove its meters and checks can fail (rule R-16), and a headless browser pre-flight on Linux. Every result, script and raw report is in the [spike README](../../spikes/window-shell/README.md#results).

| Pass/fail test | Result for pywebview |
|---|---|
| 1. Smooth token streaming through our checkpoint | Pass (step 2). 95 percent of frames within 7.1 ms and none over 50 ms while text streamed; delivery and the bridge within 2.2 ms |
| 2. A DAX editor with autocomplete from the live model | Pass (step 3). Every suggestion context on screen within 19 ms (95th percentile) on your model, and within 10 ms at 12,000 columns |
| 3. No listening port | Pass in every run of every step, with a deliberate listener as the checker's control |
| 4. A package that launches without antivirus complaints | Pass on the personal PC (step 1): 64.4 MB, Microsoft Defender clean, the window shown in 0.66 s. Signing and a managed machine wait for phase 5 (row 34) |

Step 4 then compared assistant-ui with a chat page of our own, after CopilotKit was set aside on footprint (row 41). Both drew the same stand-in Claude's markdown and our approval cards, fed by the same core through the same bridge. In the rerun on Windows (2026-11-29), both passed every check:

| | assistant-ui 0.15.36 | Our own page |
|---|---|---|
| Must-haves: pushed events, approval cards, the hostile line, the strict page policy, no port | Pass | Pass |
| While text streamed: frames, delivery, bridge (95 percent within) | 7.1 ms, 2.0 ms, 2.3 ms | 7.1 ms, 1.6 ms, 1.8 ms |
| Your slowest key press or click, hands-on | 32 ms | 32 ms |
| Code of its own | 144 lines | 152 lines |
| Script, and npm packages inside it | 1.5 MB, 155 packages | 89 KB, 2 packages |
| Versions in the chat path | assistant-ui 0.15.36 and its AG-UI adapter 0.1.10, both before 1.0 | marked 18.2.0 and DOMPurify 3.4.18 |
| Blocked reports under the strict policy, beyond our two controls | 1: zod's feature check tries `eval` once | None |

## Decision

1. **The window shell is pywebview 6.2.1 on WebView2** (row 39). PyTauri isn't needed (row 35).
2. **The bridge:**
   - The page calls Python only through plain functions passed to pywebview's `expose()`, never a `js_api` object (row 36).
   - Python pushes events into the page with `run_js`, in numbered batches (row 38). The page checks their order and reports any gap or duplicate.
   - Page addresses have no query string or fragment; settings reach the page through the bridge (B-03).
3. **Every page runs under a strict Content-Security-Policy,** loaded from local files:
   - scripts only from the app's own files, with no inline script and no `eval`; no network access (`connect-src 'none'`);
   - inline styles are allowed, because Monaco writes its own styles and has no nonce support; workers only from Blob URLs, for Monaco's worker;
   - every report the policy makes is counted against the reports expected, so a real one can't hide among them (B-07).
4. **The chat page is our own** (D-22: recommended, waiting for your call):
   - Markdown is drawn with marked. Raw HTML in a reply is shown as text, never as HTML (row 42), and DOMPurify cleans what marked makes, as a second layer.
   - It takes the core's AG-UI events through the bridge and draws our approval cards. It holds no policy or approval logic (ADR-0002).
   - No UI framework for now. assistant-ui is the fallback if the chat grows past a thin page, for example threads, branching or attachments.
5. **The DAX editor is Monaco 0.57.0,** bundled with esbuild into classic scripts that run from `file://`, with its worker started from text as a Blob worker. It gets the model's names from the app's own metadata reads, never the AI's.
6. **Interface code is bundled with esbuild and loaded from disk,** with exact versions and lock files: no CDN, and nothing downloaded at run time.

## Consequences

**Easier**
- Two packages in the chat path instead of 155: a smaller SBOM, license review and patch stream. marked is MIT; DOMPurify is MPL-2.0 or Apache-2.0 (their package files, read 2026-11-29).
- An 89 KB chat script instead of 1.5 MB.
- The markup is entirely ours: the approval card, the hostile-line handling and accessibility have nothing in their way.
- No pre-1.0 library churn in the chat path.
- The page policy's reports stay exact: our page makes none beyond our controls.

**Harder, and accepted**
- We own the chat's behavior: scrolling while text streams, the message box, and keyboard and screen reader use (workboard T-26).
- No component framework yet. If the interface grows past thin pages, choosing one is its own decision, and assistant-ui (on React) comes back into view.
- WebView2 makes its own outbound connections and sometimes binds UDP sockets (workboard T-24, parked for the enterprise phase).
- The spike's pages are JavaScript; the product's interface is TypeScript (ADR-0002), so they're ported as they move.

## Alternatives considered

| Option | Outcome | Why |
|---|---|---|
| PyTauri | Not tested | pywebview passed all four tests, and PyTauri has had no release since September 2025 (row 35) |
| assistant-ui 0.15.36 with its AG-UI runtime | Fallback | It passed every check at the same speed with about the same code of its own, but it brings 155 packages and a 1.5 MB script, versions before 1.0, and one blocked `eval` attempt from zod |
| CopilotKit 1.88.0 | Set aside | 685 packages and a 17.9 MB script for a minimal chat (row 41) |
| The page pulls events from Python | Not chosen | It passed too, but was slower at its worst moments (delivery 22 ms against 7.7 ms) and needs an answer path built on `eval` (row 38) |
| A `js_api` object for page calls | Rejected | pywebview walks its attributes unchecked, so a crafted page call reached the approval ledger in a test (row 36) |
| Raw HTML in replies, drawn after sanitizing | Rejected | One sanitizer would stand between a prompt-injected line and the page, and its harmless reports buried the policy's real ones (row 42, B-07) |

## How we will verify it

- The window-shell checks stay in the [test catalog](../testing/README.md#security-and-safety-checks-at-a-glance) with their positive controls, and the headless pre-flight runs before each Windows run.
- The release smoke test finds no listening port (ADR-0002).
- The chat page's checks: the hostile line never runs and shows as text, and every blocked report is counted.
- An accessibility check of the chat page, the approval cards and the editor (workboard T-26).
- The chat page choice is revisited if the chat needs threads, branching or attachments.
