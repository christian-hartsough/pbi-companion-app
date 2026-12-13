# 2026-12-13: T-42 live-only Desktop model list

- **Outcome:** With `--profile`, the workbench no longer offers Contoso stand-in open projects. Launch list + header file dropdown come from live `ListLocalInstances` (via Session MCP / ConnectionHolder). Honest empty state (“Open a model in Power BI Desktop” + Refresh) and error state when discovery fails. Model stage + Code calcs load from the connected live inventory; Contoso fixtures stay for `--demo` / `--pbi fake` only, with a visible Demo label. **`--profile` implies `--pbi real`**; `--pbi fake` is the explicit Contoso opt-out. Missing `PBI_MODELING_MCP_ACCEPT_EULA=true` prints a clear refuse message (app never sets it). Offline tests use Contoso fake + empty-instance env; **Windows Desktop verification is the owner’s** (row 22 — cloud never starts Microsoft’s MCP binary).
- **Workboard:** T-42 (PCAP-45). Decision log row 91.
- **Not claimed:** Live WebView2 / real Desktop discovery on this Linux session.

## Flags (after this change)

| Command | Claude | Power BI |
|---|---|---|
| `--demo` | stand-in | Contoso demo fixtures + demo badge |
| `--profile …` | real | **live Desktop** (default) |
| `--profile … --pbi fake` | real | Contoso fake MCP (offline/CI) |
| `--profile … --pbi real` | real | live Desktop (explicit) |

## Windows verify (owner)

See PR body PowerShell: fetch branch, build interface, set EULA, run workbench with profile + mcp node_modules. Open a throwaway model in Desktop, confirm launch list shows it (not Contoso), empty state when Desktop closed, Model/Code match the live model.
