# Packaging check (workboard T-18)

**Question:** does a packaged Windows app built on Pydantic AI hit a wall that the other model-layer route wouldn't? That route is the official Claude and MCP SDKs, with our own loop. The variables are size, startup time, whether it runs once frozen, and how Microsoft Defender treats it. It's the last unvetted variable before the model-layer decision ([T-02](../../WORKBOARD.md#1-tasks), [D-05](../../docs/brainstorm/open-questions.md#d-05)), and a risk the brief names (EDR false positives, [§12](../../docs/enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution)).

## What it builds

Two small apps, frozen the same way with PyInstaller 6.22.3 as one-folder builds:

| Route | App | What it runs when started |
|---|---|---|
| Pydantic AI | [`smoke_pydantic_ai.py`](smoke_pydantic_ai.py) | A governed turn: Pydantic AI and the Anthropic SDK against a fake Claude server in the same process, through our checkpoint. The write pauses for approval, then runs once. Then Pydantic AI's MCP client lists Microsoft's tools. |
| Official SDKs alone | [`smoke_sdk_only.py`](smoke_sdk_only.py) | One message through the Anthropic SDK against the same fake. Then the official MCP client lists Microsoft's tools. |

Both reuse the limit suite's harness (governance prototype, endpoint adapter, fake Claude), so the frozen code is the code we tested. The difference between the two builds is what Pydantic AI adds.

[`build_and_measure.py`](build_and_measure.py) builds each app. It then measures it, times a cold start and two warm starts, and runs it. It checks that nothing was removed by real-time protection, and asks Microsoft Defender to scan it, report only. The results go to `packaging-report.json`: sizes, timings and results, with no personal paths.

## Run it on Windows

```powershell
cd C:\src\pbi-companion-app
git pull --rebase                                        # brings this folder
cd C:\src\pbi-companion-app\spikes\packaging
py -3.13 -m venv .venv                                   # its own Python, so the limit suite stays as tested
.venv\Scripts\python -m pip install -r requirements.txt
$env:PBI_MODELING_MCP_ACCEPT_EULA = "true"               # lets the apps start Microsoft's server; only if you accept its license
.venv\Scripts\python build_and_measure.py                # about 5 to 10 minutes
```

**Only if the summary's Defender column says the scan didn't complete:** run the scan again from a terminal opened with **Run as administrator**:

```powershell
cd C:\src\pbi-companion-app\spikes\packaging
.venv\Scripts\python build_and_measure.py --scan-only
```

**Then push the report:**

```powershell
cd C:\src\pbi-companion-app\spikes\packaging
git add packaging-report.json
git commit -m "T-18: packaging check on Windows"
git pull --rebase
git push
```

If Windows Security warns about a file during the build or the run, don't restore or allow it. Note what it said: that's the finding.

## Results

**Windows (2026-11-28): no wall.** The machine ran Windows 11, Python 3.13.17 and PyInstaller 6.22.3. The raw report is [`packaging-report.json`](packaging-report.json).

| Route | Size | Files | Build | Cold start | Warm start | Full smoke test | Defender |
|---|---|---|---|---|---|---|---|
| Pydantic AI | 61.9 MB | 210 | 68 s | 4.8 s | 3.7 s | Passed in 5.4 s, including Microsoft's real server: 21 tools over stdio | No threats; nothing removed |
| Official SDKs alone | 53.4 MB | 171 | 45 s | 3.5 s | 2.4 s | Passed in 4.2 s, including Microsoft's real server: 21 tools | No threats; nothing removed |

- **Pydantic AI adds 8.5 MB (16 percent) and about 1.2 s of startup.** The numbers are the same on Linux.
- **Both pass the security checks.**
  - Both unsigned builds passed a Microsoft Defender scan, which ran without admin rights.
  - Real-time protection removed nothing, during the build or the runs.
- **Most of the size is shared:**
  - `cryptography` (9.9 MB, pulled in by the MCP SDK);
  - the Python runtime (6.1 MB);
  - OpenSSL (7.3 MB);
  - `pydantic_core` (5.8 MB).
- **Microsoft's server adds 40.1 MB** on top. The Python core and the server together come to about 100 MB, before the window shell.
- **Startup is the cost to watch.** 3.7 s warm, just for the imports, is noticeable in a desktop app. The window can open first and load the model layer behind it (T-04).

**Linux reference (cloud session, 2026-11-28).** Both builds work frozen, with the governed turn and the MCP tool list passing against a stand-in server.

| Route | Size | Files | Cold start | Warm start |
|---|---|---|---|---|
| Pydantic AI | 78.7 MB | 137 | 2.9 s | 2.9 s |
| Official SDKs alone | 70.2 MB | 98 | 2.0 s | 1.9 s |

- **Pydantic AI adds about 8.5 MB and about 0.9 s of startup.**
- **Most of both builds is shared:** the Python runtime, then `cryptography` (14 MB, which the MCP SDK pulls in) and `pydantic_core` (5 MB).
- **Windows:** not run yet.

## Not covered here

- **Code signing, and SmartScreen** for downloaded files: a locally built file carries no download mark, so SmartScreen doesn't check it.
- **MSIX or installer packaging** ([D-11](../../docs/brainstorm/open-questions.md#d-11)).
- **Antivirus products other than Defender,** and multi-engine scanning (that would mean uploading the build to a third party).
- **One-file builds:** they unpack themselves at startup and are flagged more often.
