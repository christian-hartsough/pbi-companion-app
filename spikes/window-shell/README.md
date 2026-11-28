# Window-shell spike (workboard T-04)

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
2. **Streaming chat through our checkpoint:**
   - a fake Claude streams into the window while it stays responsive;
   - an approval card round trip;
   - whether Pydantic AI's AG-UI events reach the page through pywebview's bridge, with no local web server.
3. **The Monaco DAX editor,** with autocomplete fed from the Throwaway model through Microsoft's server.
4. **Chat building blocks:** assistant-ui against CopilotKit against a thin component of our own, rendering our approval card.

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

## Results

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

