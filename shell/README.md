# App shell

The product window (T-31, [ADR-0006](../docs/adr/0006-window-shell-and-chat-page.md)): pywebview, `expose()` only, push via `run_js`, pages from [`interface/dist`](../interface/).

```text
python -m shell --demo              # offline stand-in Claude + Contoso fake (chat page)
python -m shell.workbench --demo    # Rune workbench: launch greeting → band (= chat + takeover) + stages
python -m shell.workbench --demo --force-splash   # delay ready past 5s so the hover splash appears
python -m shell --profile endpoint.json                  # real Claude + Contoso fake Power BI (default)
python -m shell --profile endpoint.json --pbi real --file "Throwaway Model"
python -m shell --demo --data-root %LOCALAPPDATA%\PBICompanion --file-key contoso-demo
python -m shell.editor --source fake --auto
python -m shell.editor --source real --file "Throwaway Model"   # Windows; pinned MCP + license
```

`--pbi real` (with `--profile`) starts Microsoft's pinned modeling server through `companion.powerbi.server` and Connects via `ConnectionHolder` (rows 28, 55). Needs a person-accepted license (`PBI_MODELING_MCP_ACCEPT_EULA=true`), the pinned platform package under `--mcp-node-modules` / `$PBI_MCP_NODE_MODULES` / `.mcp-server/node_modules`, and Power BI Desktop with the model. Never run that binary in the cloud (row 22). `--demo` and `--pbi fake` stay Contoso-only for offline/CI.

Chat expose surface: `ready`, `ping`, `send`, `respond`, `undo`, `history_load`, `history_save`, `canvas_load`, `canvas_save`, `image_generation_capabilities`, efficiency helpers, `mark`, `finish`. Workbench also exposes `list_open_projects` (demo Contoso stand-ins today; hook for Desktop discovery). `undo(change_id)` is a thin bridge to `Session.undo`. `history_load` / `history_save` persist the History Change Log under `{data_root}/history/{file_key}/ledger.json` (cap 200; Contoso seed only when empty). `canvas_load` / `canvas_save` persist Canvas design specs under `{data_root}/canvas/{file_key}/` (versions capped at 50). `image_generation_capabilities` gates Generate until a real image provider adapter exists. Audit/snapshots/history/canvas share `--data-root` (default `%LOCALAPPDATA%\PBICompanion`).

Build the pages first: `cd interface && npm ci && npm run build`. Pages load under ADR-0006 CSP (default `--page strict`). Chat markdown never emits `<a href>`; `navigation.py` injects a click/`window.open` guard on load.

Offline tests (no window):

```text
pip install -r shell/requirements.txt
cd shell && python -m pytest
```

The window-shell spike stays as the measured evidence record; this package is the product home.
