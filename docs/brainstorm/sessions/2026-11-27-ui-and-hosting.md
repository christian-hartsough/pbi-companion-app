# 2026-11-27: Interface architecture and hosting

- **Outcome:** decisions 6 to 15 in the [decision log](../../decisions.md); [ADR-0002](../../adr/0002-ui-architecture-python-core-webview2.md); [ADR-0003](../../adr/0003-deployment-tiers-and-file-storage.md); [delivery plan](../../plan/delivery-plan.md)

## Questions we worked through

1. **Is Streamlit the right interface?** No. It is a local web server in a browser tab, its rerun-on-every-click model fights a streaming agent, the hardest pieces (DAX editor, model map) would bypass it, and it is heavy to package.
2. **Is there anything better than a native desktop app (then called "Option B")?** We surveyed Open WebUI, Chainlit, NiceGUI, Flet, PyTauri, Tauri, Electron, .NET, MCP Apps inside existing hosts, Copilot in Power BI Desktop, and Tabular Editor 3. Nothing beat a Python core with a TypeScript interface in a WebView2 window. Flet was the closest pure-Python challenger, but the editor and model map would have to be built in Flutter, without Monaco. PyTauri is a shell option within the native desktop app approach.
3. **Tabular Editor 3?** Its AI assistant overlaps heavily with our model-side features, but its interface doesn't fit our users. Not adopting it.
4. **Would OneDrive or SharePoint storage let a server-side tool (like Open WebUI) work?** No. Storage moves the file, not the engine. .pbix files can't be edited on a server, PBIP edits there lose the live engine, and published-model edits hit production and need capacity.
5. **What about Power BI Desktop and our app on a cloud PC?** Better for safety, on two conditions: one user per machine, and PBIP projects in git rather than synced folders. That became the future Strict tier.

## What Open WebUI is, for the record

An open-source, self-hosted chat website, similar to ChatGPT, that a company runs on its own server. Many users share one installation through their browsers, and it connects to whichever AI models the admins configure. It is a shared web application, not a computer, so it can't run Power BI Desktop. A cloud PC is the opposite: a whole Windows computer per user, running any Windows app, our app included, unchanged.

## Also decided

- **Option B renamed** to "native desktop app", so it's named for what it is.
- **Added an Open WebUI comparison:** what it is, how it differs from this app, and why we chose against building on it: [Open WebUI vs. the native desktop app](../../architecture/open-webui-vs-native-desktop-app.md).
- **Started [WORKBOARD.md](../../../WORKBOARD.md)** for tasks, bugs, potholes and working rules, and added [CLAUDE.md](../../../CLAUDE.md) so every session follows them (decision log row 16).
- **Claude now, a ChatGPT version later** ([ADR-0004](../../adr/0004-claude-first-chatgpt-later.md)): one model interface in the core, an OpenAI adapter later, never a fallback. Closes D-01 and T-01.
- **Owner fields removed** from the workboard, ADRs and notes: one person works on this (decision log row 18).
- **T-02 factors written up** in [D-05](../open-questions.md#d-05): official SDKs with our own loop recommended; Pydantic AI runner-up; LangChain last.

## Later the same day: Pydantic AI limit tests

- **Direction for the model layer: Pydantic AI on the official SDKs,** provided it hits no wall on our deepest controls. LangChain is dropped (decision log row 19).
- **Built a limit suite** ([spikes/pydantic-ai-limits](../../../spikes/pydantic-ai-limits/README.md)). The real Pydantic AI and the real Anthropic SDK run against a fake Claude server and a fake Power BI MCP server, with a model that misbehaves on purpose. **46 of 46 pass offline.**
- **Findings:** approvals need our own ledger; two defaults needed one hook each; fallback features are opt-in and banned; all seven Claude hosts work; Pydantic AI 2.x had renamed several APIs (PH-05 again).
- **New rule R-14:** no recommendation until every major variable is known and vetted (decision log row 20). Remaining checks: the live tier (T-14) and the Windows check (T-15).

## Test documentation and the first live run

- **Test catalog** in [docs/testing](../../testing/README.md): every test, what it proves, the requirement it covers, its latest result, and a run log. `tools/check_test_catalog.py` enforces it (rule R-15, decision log row 21).
- **Which Power BI MCP server:** the tests use our own fake. The product will use Microsoft's Power BI Modeling MCP server (`@microsoft/powerbi-modeling-mcp`). Running against the real one is T-15.
- **First live test passed:** a real 401 from Anthropic is classified correctly. The other two need `ANTHROPIC_API_KEY`, which can only be an environment variable for Anthropic's hosts (PH-10).

## Keys: the test run and the enterprise version

- **Live tests:** leaning toward running them on the Windows machine with T-15, with the key set only in that terminal session, never in the repo.
- **Enterprise key control** is now one table in [brief §6.1](../../enterprise/enterprise-readiness-brief.md#61-who-holds-the-keys). No API key on laptops: people sign in with their work identity, and IT holds the permission or the key, locks the endpoint by policy, and revokes in one place. Real Entra ID sign-in to Foundry is unvetted: new task T-16.

## Next session

1. Decide [D-01](../open-questions.md#d-01) and [D-05](../open-questions.md#d-05).
2. Walk the feature list and tag each feature v1 / later / cut.
3. Run the shell spike ([D-21](../open-questions.md#d-21), [D-22](../open-questions.md#d-22)).

## On the Windows machine: the kit, and what Microsoft's package says

- **Windows checks** are in the [spike README](../../../spikes/pydantic-ai-limits/README.md#windows-checks):
  - the offline suite on Windows;
  - the live tier, with the key typed at a masked prompt;
  - a read-only probe of Microsoft's real server ([`probe_real_mcp.py`](../../../spikes/pydantic-ai-limits/windows/probe_real_mcp.py)). It was checked here against stand-in servers only.
- **What Microsoft's package says.** Sources: npm `@microsoft/powerbi-modeling-mcp` 1.0.1 and its GitHub README, both read 2026-11-27.
  - **Status:** generally available since 1.0.0 (2026-09-25). Our docs still said "public preview" (PH-05 again).
  - **License:** the package files say MIT, but use requires accepting a separate Microsoft license (T-07).
  - **Usage data:** it may send usage data to Microsoft, and there's no documented off switch. The brief's "no telemetry" was wrong for the app as a whole and is now corrected (PH-11, D-24, T-17).
  - **Other behavior:**
    - It has a `--readonly` mode.
    - It keeps its own audit log for seven days.
    - It returns DAX results as MCP resources by default.
    - It returns 1,000 rows per query by default, and at most 100,000.
  - **Launcher:** its npm launcher installs a missing platform package from npm at run time, so the product ships the binary instead (brief §12).
  - **License tool:** it has an `accept_eula` tool, and the agent may never call it (decision log row 23).
- **Running Microsoft's binary here was blocked** by the session's safety check, so we test it on Windows only (decision log row 22, PH-12).

## First run on Windows

- **Setup:** Python 3.13.17 was installed. The setup block also upgraded Git and Node, because it mixed install-only-if-missing commands into the must-run lines (PH-14).
- **Offline suite: 45 of 46.** The one failure, `test_no_network_connections_except_the_endpoint`, saw no connections at all:
  - **Cause:** asyncio's default loop on Windows connects through `ConnectEx`, which raises no `socket.connect` audit event (B-02).
  - **Fix:** the test now also records `sock_connect` on both asyncio loop families.
  - **Why it failed instead of passing:** it requires the endpoint connection to be seen, so it failed loudly. That became rule R-16 (decision log row 24).

## Live run on Windows

- **Offline suite on Windows: 46 of 46** after the B-02 fix.
- **Live tier:**
  - The wrong-key test passed.
  - The API refused the other two with "Your credit balance is too low to access the Anthropic API". The test account has no API credit. API use is billed in the Claude Console, separately from a Claude.ai subscription.
- **What it taught us:** out of credit is its own failure class.
  - Pydantic AI maps it to `ModelQuotaExceededError`, and the SDK doesn't retry it.
  - The fake didn't have this class, so three offline cases now cover it (49 of 49 on Linux).
  - The spec's failure table has a new `quota_exhausted` row.
- **Instruction fixes (PH-15):** every command block now starts by changing to its folder by full path, and a line that waits for input comes last in its block.
