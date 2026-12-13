# App shell

The product window (T-31, [ADR-0006](../docs/adr/0006-window-shell-and-chat-page.md)): pywebview, `expose()` only, push via `run_js`, pages from [`interface/dist`](../interface/).

```text
python -m shell --demo              # offline stand-in Claude + Contoso fake (chat page)
python -m shell.workbench --demo    # Rune workbench: launch greeting → band (= chat + takeover) + stages (Demo badge)
python -m shell.workbench --demo --force-splash   # delay ready past 5s so the hover splash appears
python -m shell --profile endpoint.json                  # real Claude + live Power BI Desktop (default --pbi real)
python -m shell.workbench --profile endpoint.json        # same; launch list from Desktop ListLocalInstances
python -m shell --profile endpoint.json --pbi fake       # real Claude + Contoso fake Power BI (offline/CI opt-out)
python -m shell --profile endpoint.json --pbi real --file "Throwaway Model"
python -m shell --demo --data-root %LOCALAPPDATA%\PBICompanion --file-key contoso-demo
python -m shell.editor --source fake --auto
python -m shell.editor --source real --file "Throwaway Model"   # Windows; pinned MCP + license
```

**`--profile` implies `--pbi real`** (decision log row 91 / T-42): Microsoft's pinned modeling server through `companion.powerbi.server` and Connect via `ConnectionHolder`. Needs a person-accepted license (`PBI_MODELING_MCP_ACCEPT_EULA=true` — clear refuse message if unset), the pinned platform package under `--mcp-node-modules` / `$PBI_MCP_NODE_MODULES` / `.mcp-server/node_modules`, and Power BI Desktop with a model open. Never run that binary in the cloud (row 22). `--demo` and `--pbi fake` stay Contoso-only for offline/CI and show a Demo label in the workbench.

Workbench launch / header file list: `list_open_projects` returns live Desktop instances in real mode (honest empty: “Open a model in Power BI Desktop” + Refresh; honest error if discovery fails). Contoso stand-ins only in demo/fake. `connect_open_project` retargets Connect; `get_model_inventory` feeds Model stage + Code calcs from the connected model.

Chat expose surface: `ready`, `ping`, `send`, `respond`, `undo`, `history_load`, `history_save`, `canvas_load`, `canvas_save`, `image_generation_capabilities`, efficiency helpers, `mark`, `finish`. Workbench also exposes `list_open_projects`, `connect_open_project`, `get_model_inventory`. `undo(change_id)` is a thin bridge to `Session.undo`. `history_load` / `history_save` persist the History Change Log under `{data_root}/history/{file_key}/ledger.json` (cap 200; Contoso seed only when empty). `canvas_load` / `canvas_save` persist Canvas design specs under `{data_root}/canvas/{file_key}/` (versions capped at 50). `image_generation_capabilities` gates Generate until a real image provider adapter exists. Audit/snapshots/history/canvas share `--data-root` (default `%LOCALAPPDATA%\PBICompanion`).

Build the pages first: `cd interface && npm ci && npm run build`. Pages load under ADR-0006 CSP (default `--page strict`). Chat markdown never emits `<a href>`; `navigation.py` injects a click/`window.open` guard on load.

Offline tests (no window):

```text
pip install -r shell/requirements.txt
cd shell && python -m pytest
```

The window-shell spike stays as the measured evidence record; this package is the product home.
