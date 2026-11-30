# App shell

The product window (T-31, [ADR-0006](../docs/adr/0006-window-shell-and-chat-page.md)): pywebview, `expose()` only, push via `run_js`, pages from [`interface/dist`](../interface/).

```text
python -m shell --demo              # offline stand-in Claude + Contoso fake
python -m shell --profile endpoint.json
python -m shell --demo --data-root %LOCALAPPDATA%\PBICompanion --file-key contoso-demo
python -m shell.editor --source fake --auto
```

Chat expose surface: `ready`, `ping`, `send`, `respond`, `undo`, `mark`, `finish`. `undo(change_id)` is a thin bridge to `Session.undo` for Desktop confirmation until History UI (phase 4). Audit/snapshots go under `--data-root` (default `%LOCALAPPDATA%\PBICompanion`).

Build the pages first: `cd interface && npm ci && npm run build`. Pages load under ADR-0006 CSP (default `--page strict`). Chat markdown never emits `<a href>`; `navigation.py` injects a click/`window.open` guard on load.

Offline tests (no window):

```text
pip install -r shell/requirements.txt
cd shell && python -m pytest
```

The window-shell spike stays as the measured evidence record; this package is the product home.
