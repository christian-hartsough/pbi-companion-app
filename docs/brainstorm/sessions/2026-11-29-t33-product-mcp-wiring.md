# 2026-11-29: Product MCP wiring into chat Session (T-33)

- **Outcome:** Chat `--profile` can use Microsoft's pinned MCP server (`--pbi real`) with app-managed Connect via `ConnectionHolder`. Contoso fake remains the default for offline/CI (`--pbi fake`, `--demo`). Decision log row 55. **39 shell / 153 core offline tests** on Linux. **No Desktop / WebView2 / real-binary claim.**
- **Workboard:** T-33 (Desktop confirmation prep after T-25 / T-32).
- **Bugbot:** Connect miss keeps MCP up; no `RUN_ERROR` on miss (composer busy); Connect exceptions become send refusals; `send` retries Connect after Desktop opens.

## What landed

| Piece | Role |
|---|---|
| `shell/pbi_backend.py` | Selects Contoso fake vs `companion.powerbi.server` toolset + holder |
| `shell/chat.py` | `--pbi`, `--file`, `--port`, `--mcp-node-modules`; `build_session` uses the backend |
| `companion/session.py` | Soft Connect when unpinned; miss keeps MCP up; `send` retries (row 28) |
| `shell/editor.py` | Real source uses the same core launcher (no spike `probe_real_mcp` import) |
| Offline tests | Wiring switch, license refusal, Connect-on-start / skip-when-pinned / miss-and-retry |

## How to run on Windows (not proven here)

```text
# person accepts Microsoft's license first (row 23)
set PBI_MODELING_MCP_ACCEPT_EULA=true
npm install --prefix .mcp-server @microsoft/powerbi-modeling-mcp@1.0.1
python -m shell --profile <local-profile> --pbi real --file "<throwaway>" --mcp-node-modules .mcp-server/node_modules
```

## Left (Desktop-only or later)

- Starting Microsoft's binary, Connect against a live Desktop model, WebView2, Credential Manager, live Claude, undo/drift/reconnect freshness on the real server.
- History / Undo UI (phase 4); expose `undo` from T-32 remains the thin confirmation surface.
