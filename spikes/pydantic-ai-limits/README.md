# Pydantic AI limit tests (workboard T-14)

**Question:** Pydantic AI would save us a lot of work as the model layer ([D-05](../../docs/brainstorm/open-questions.md#d-05), decided by [ADR-0005](../../docs/adr/0005-model-layer-pydantic-ai.md)). Does it hit a wall on any of the deepest controls we plan to have?

**Answer so far (2026-11-28): no wall found, offline or live.**
- **Offline:** 53 of 53 pass on Linux, stable across runs. On Windows, 46 of 46 pass; the three newest cases were added after that run.
- **Live: 3 of 3 pass** against the real Claude API, on Windows.
- **Two library defaults differ from our spec**, and one small hook of ours fixes each.
- **Microsoft's real MCP server and a packaged build are now vetted** on Windows (T-15, T-18): no wall. The [end of this page](#not-yet-vetted) lists what's left.

## How the test works

Nothing inside Pydantic AI is mocked. The real library runs against stand-ins for the outside world.

| Real | Fake |
|---|---|
| The Pydantic AI agent loop, toolsets and hooks | The Claude endpoint: a local server that plays scripted responses (errors, refusals, cut-off tool calls, stalls, dropped connections) and **records every request it receives** |
| The official Anthropic SDK, all seven host clients | The Power BI modeling MCP server: a separate stdio process shaped like Microsoft's (one tool per object type, with an `operation` argument). It **logs every write** and carries canary strings that prove what crossed the egress boundary. |
| Pydantic AI's MCP client (`MCPToolset`, over stdio) | |
| Our governance prototype (`harness/governance.py`) | |

The fake MCP server is **not** Microsoft's: see [which Power BI MCP server the tests use](../../docs/testing/README.md#which-power-bi-mcp-server-do-the-tests-use).

In most tests the fake model **misbehaves on purpose**: it calls hidden tools, falls for a prompt injection, gets forged approvals, or sends broken arguments. A control only passes if it holds whatever the model does.

## Run it

```text
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                       # offline suite, about a minute, no key needed

# Optional live tier against the real Claude API (a few cents):
RUN_LIVE=1 ANTHROPIC_API_KEY=... .venv/bin/python -m pytest -m live
```

## Windows checks

Workboard T-14 (the live tier) and T-15 (Microsoft's real server). Run these on the Windows machine, in PowerShell. You need Git, Python 3.13 (the version the suite passed on) and Node.js 18 or newer. The commands assume the repo is cloned to `C:\src\pbi-companion-app`: a short folder keeps Windows' 260-character path limit out of the way. Every block starts by changing to its folder, so it works from anywhere.

**1. The offline suite on Windows** (no key, no network):

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits
py -3.13 -m venv .venv                                   # a private Python for this spike
.venv\Scripts\python -m pip install -r requirements.txt  # the exact versions the suite passed on
.venv\Scripts\python -m pytest                           # expect: 53 passed, 3 skipped (the live tier)
```

**2. The live tier** (T-14). You need a Claude API key whose account has API credit. API use is billed in the Claude Console, separately from a Claude.ai subscription. Without credit, two tests fail with "Your credit balance is too low". The key is typed at a masked prompt, so it stays out of the repo, the chat and PowerShell's history.

Part 1: paste these two lines, then paste the key at the prompt. The prompt line comes last on purpose: a line pasted after it would be read as the key.

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits
$env:ANTHROPIC_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Claude API key" -AsSecureString)).Password
```

Part 2, once the prompt is back:

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits
$env:RUN_LIVE = "1"                                      # turn on the live tier
.venv\Scripts\python -m pytest -m live -v                # expect: 3 passed
Remove-Item Env:ANTHROPIC_API_KEY, Env:RUN_LIVE          # forget the key as soon as the run ends
```

**3. Microsoft's real server, read only** (T-15, step 1). [`windows/probe_real_mcp.py`](windows/probe_real_mcp.py) starts the pinned server through Pydantic AI's MCP client in each of its modes. It records the tools, their hints and what `--readonly` changes, and calls no tool. Power BI Desktop doesn't need to be open. Before you run it:
- Read Microsoft's license for the server: <https://go.microsoft.com/fwlink/?LinkId=2381247>. Set the variable below only if you accept it.
- Microsoft's README says the server "may collect information about you and your use of the software and send it to Microsoft". It documents no way to turn that off (workboard T-17).

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits\windows
npm.cmd install --prefix .mcp-server @microsoft/powerbi-modeling-mcp@1.0.1  # npm.cmd sidesteps PowerShell's script policy
$env:PBI_MODELING_MCP_ACCEPT_EULA = "true"               # only if you accept the license; this terminal only
..\.venv\Scripts\python probe_real_mcp.py                # writes real-mcp-tools.json
```

**Send back:** the last lines of each run. Commit and push `windows\real-mcp-tools.json`: it holds only Microsoft's tool descriptions, no model data. `.mcp-server\` is git-ignored.

**4. Reads and refusals against a throwaway model** (T-15, step 2). [`windows/probe_real_reads.py`](windows/probe_real_reads.py) runs Microsoft's server with `--readonly`, connects to the open Desktop model, and sends 21 planned calls through our checkpoint ([`harness/real_surface.py`](harness/real_surface.py)). A scripted stand-in plays the AI. Nothing changes: refused calls target an object that doesn't exist, and the one change is declined. The report keeps structure only.

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits\windows
git pull --rebase                                        # the latest probe
$env:PBI_MODELING_MCP_ACCEPT_EULA = "true"               # only if you accept the license; this terminal only
..\.venv\Scripts\python probe_real_reads.py --file Throwaway --measure Actual --table Fact
```

Then commit and push `windows\real-mcp-step2.json` (`git add`, `git commit`, `git pull --rebase`, `git push`).

**5. Governed writes against the throwaway model** (T-15, step 3). [`windows/probe_real_writes.py`](windows/probe_real_writes.py) **makes real changes, and undoes them.** Run it only on a throwaway model.
- **What it does:** it creates a probe measure, edits its description and deletes it, each after an approval it gives for you. It also sends a bad batch and tries a change on a read-only server.
- **Sessions:** it runs five server sessions, to see whether Microsoft's server asks its own question before writing.
- **Safety:** the measure you name is only read, and it's checked at the end. Changes stay in Desktop's memory unless you save, so choose Don't Save when you close Desktop.

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits\windows
git pull --rebase                                        # the latest probe
$env:PBI_MODELING_MCP_ACCEPT_EULA = "true"               # only if you accept the license; this terminal only
..\.venv\Scripts\python probe_real_writes.py --file Throwaway --measure Actual --table Fact
```

Then commit and push `windows\real-mcp-step3.json` the same way.

**6. The token count** (T-19). [`windows/probe_token_count.py`](windows/probe_token_count.py) counts what Microsoft's tool definitions cost per request. It covers the tools at Tier 1 and Tier 2, as Microsoft writes them and as Pydantic AI sends them, plus each tool's own share.
- It reads the tool list from step 3's report, so the server and Desktop don't need to run.
- Token counting is free and has its own rate limit.

Part 1: paste these lines, then paste the key at the prompt. The prompt line comes last.

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits\windows
git pull --rebase                                        # the latest script
$env:ANTHROPIC_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Claude API key" -AsSecureString)).Password
```

Part 2:

```powershell
cd C:\src\pbi-companion-app\spikes\pydantic-ai-limits\windows
..\.venv\Scripts\python probe_token_count.py               # about 30 free token-count requests
Remove-Item Env:ANTHROPIC_API_KEY                          # forget the key
```

Then commit and push `windows\real-mcp-token-count.json` the same way.

Next steps for T-15, once step 1 is in: connect to a sample model in Desktop and run reads; then a governed write on a throwaway model; then package the harness.

## Results

- **Offline: 49 of 49 pass on Linux,** stable across runs and a fresh install of the pinned requirements. **On Windows, 46 of 46** (before the three quota cases were added). The first Windows run found a blind spot in one test's network watcher (workboard B-02), fixed the same day.
- **Live: 3 of 3 on Windows (2026-11-28).**
  - Real Claude accepts adaptive thinking and effort through Pydantic AI.
  - A write the model chose to make paused for approval, then ran exactly once.
  - Prompt caching read on the second request.
  - A wrong key is reported as a sign-in failure.
  - The first attempt was refused because the test account had no API credit. That taught us item 10 below.

- **Microsoft's real server, step 1 (2026-11-28):** the probe ran on Windows. The server offers 21 tools in both modes, and `--readonly` changes nothing in the list. Each tool takes one `request` object whose `operation` is free text. Findings and a draft operation classification: [Microsoft's MCP server: its tools, and how we govern them](../../docs/architecture/mcp-tool-surface.md).
- **Microsoft's real server, step 2 (2026-11-28):** 20 of 21 against a throwaway PBIP project in Desktop.
  - Every safety check passed, and Microsoft's own audit log confirms that no refused or declined call reached the server.
  - The one miss was the probe's own expectation: GetConnection needs a connection name. Fixed, and **the rerun passed 22 of 22**.
- **Microsoft's real server, step 3 (2026-11-28):** every check passed.
  - Approved writes land and approved deletes remove them.
  - `--readonly` refuses writes when called.
  - A batch with one bad item applies nothing, and updates are partial.
  - The server asked no confirmation of its own, so our approval is the only one.
  - Details: [tool-surface doc, section 5](../../docs/architecture/mcp-tool-surface.md#5-what-step-3-showed-2026-11-28-on-windows).
  - Findings are in [section 4 of the tool-surface doc](../../docs/architecture/mcp-tool-surface.md#4-what-step-2-showed-2026-11-28-on-windows).

Every test, what it proves, the requirement it covers and its latest result are in the **[test catalog](../../docs/testing/README.md#catalog-pydantic-ai-limit-suite)**.

## What we learned

1. **No walls.** Every control was buildable on Pydantic AI's extension points: a `WrapperToolset` for the tool-call checkpoint, plus two hooks (`after_model_request`, `on_tool_validate_error`).
2. **Pydantic AI trusts the resume path's approvals.** A write runs if the code resuming the run says it's approved. Our own ledger (tied to the exact arguments, single use) is what makes approvals tamper-proof.
3. **Two defaults differ from our spec**, and each takes one hook to fix:
   - **A tool call cut off by the output limit:** the library tells the model the arguments were invalid JSON and asks again. It raises `IncompleteToolCall` only after the retry budget runs out. Our hook stops the run instead, as spec §9 requires.
   - **Calls with invalid arguments** never reach the toolset checkpoint. Our hook audits them, then lets the model correct itself.
4. **Fallback features exist, but all are opt-in:** `FallbackModel`, the `ModelFallback` capability, and the `RetryOnModelErrors` capability. Anthropic's server-side `fallbacks` can only be sent via `extra_body`. The static test bans all of them.
5. **Pydantic AI adds no retries of its own.** The SDK's `max_retries` governs. One documented re-send exists, read from the source but not exercised here: if Anthropic rejects a stale reasoning block, Pydantic AI re-sends once, to the same endpoint and model, with a warning. Our audit hook would capture it.
6. **Host coverage is wider than documented.** Claude Platform on AWS and Claude on Google Cloud work, because their clients subclass the standard one.
7. **Outside facts moved, again (PH-05).** Pydantic AI 2.x changed APIs our earlier research described:
   - `MCPServerStdio` is now `MCPToolset`.
   - `run_stream_events()` is now a context manager.
   - `usage` is now a property, not a method.
   - The MCP SDK 2.x renamed `FastMCP` to `MCPServer`.

   So we pin versions (`requirements.txt`) and use this suite as the upgrade regression test.
8. **MCP SDK 2.x hides the text of unexpected exceptions** from the model, which is a safe default. A server must raise `ToolError` for messages the model should see. Microsoft's server does: its errors name what's missing and point to its Help operation. They reach the model as a retry prompt (T-15 step 2).
9. **Cosmetic:** Pydantic AI prints a promotional banner in terminals. It makes no network calls, and `PYDANTIC_AI_NO_BANNER=1` turns it off.
10. **The live run found a failure class the fake didn't have: out of credit.** The real API sends a 400 that only its message identifies.
   - Pydantic AI 2.76.0 maps four cases to `ModelQuotaExceededError` (read from its source): that 400, a spend limit the user set, the 402 billing error, and the monthly spend cap.
   - The SDK retries none of them except the spend cap. That one arrives as a 429, so it gets the usual bounded retries.
   - Three offline cases now cover it, and the spec's failure table has a `quota_exhausted` row.

## Not yet vetted

Rule R-14: no recommendation while a major variable is unvetted. These remain:

| Variable | Why it matters | How to vet it |
|---|---|---|
| Usage data sent to Microsoft | Microsoft's README says the server may send usage data to Microsoft, with no documented off switch. That changes brief §7.1. | Workboard T-17: watch its connections, and test whether it still works with outbound traffic blocked except localhost |

## Layout

| Path | What it is |
|---|---|
| `harness/fake_anthropic.py` | The scripted fake Claude server; it records every request |
| `harness/fake_pbi_mcp.py` | The fake Power BI modeling MCP server (stdio), with write logs and canaries |
| `harness/governance.py` | The governance prototype: checkpoint, approval ledger, audit, hooks. It imports no provider SDK. |
| `harness/endpoint.py` | The endpoint adapter: one profile becomes one Claude client. It's the only module that imports a provider SDK. |
| `harness/scenario.py` | The test rig that wires everything into one agent |
| `tests/` | The tests: governance, wire and endpoint, hosts, static rules, and the live tier |
| `harness/real_surface.py` | The checkpoint's policy for Microsoft's real server: every operation classified ([tool surface §3](../../docs/architecture/mcp-tool-surface.md#3-operation-classes-draft)) |
| `windows/probe_real_writes.py` | T-15 step 3: governed writes against a throwaway Desktop model, five server sessions, and a final check ([Windows checks](#windows-checks), step 5) |
| `windows/probe_real_reads.py` | T-15 step 2: reads and refusals against a throwaway Desktop model, with Microsoft's audit log as the witness ([Windows checks](#windows-checks), step 4) |
| `windows/probe_real_mcp.py` | The read-only probe of Microsoft's real server ([Windows checks](#windows-checks), step 3). It starts the server's binary directly, never through Microsoft's npm launcher, and keeps secrets out of the server's environment. |

**Versions tested:** pydantic-ai-slim 2.76.0, anthropic 2.14.0, mcp 2.3.0, fastmcp-slim 4.2.6, Python 3.13.18 on Linux (cloud session) and Python 3.13.17 on Windows.
