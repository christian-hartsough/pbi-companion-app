# Interface

The window's pages ([ADR-0006](../docs/adr/0006-window-shell-and-chat-page.md), decision log row 46): our own chat page and the Monaco DAX editor. Python opens them from `dist/` through plain `file://` addresses; the shell pushes AG-UI events in with `run_js`.

## Build

```text
cd interface
npm ci
npm run build
```

Output lands in `dist/` (gitignored). Classic scripts only: no ES modules at run time, so `file://` works.

| Output | Source |
|---|---|
| `dist/chat/` | `chat/` — marked 18.2.0 and DOMPurify 3.4.18 |
| `dist/editor/` | `editor/` — Monaco 0.57.0 with a Blob worker |
| `dist/workbench/` | `workbench/` — launch splash (≥5s) + Rune greeting + open-project pick; **Launch session** opens full Rune takeover chat (persona opener from [`docs/rune-persona.md`](../docs/rune-persona.md)), then band + stages |
| `dist/*/tokens.css` | `shared/tokens.css` — Rune palette variables |

## Rules that stay here

- Page addresses have no `?` or `#` (B-03). Settings arrive through the bridge after `ready`.
- Every product page ships a strict Content-Security-Policy (`connect-src 'none'`, scripts only from our files) per [ADR-0006](../docs/adr/0006-window-shell-and-chat-page.md). The shell defaults to `strict.html`.
- Chat replies show raw HTML as text (decision log row 42). Markdown links are rendered as plain text, never `<a href>`, so a prompt-injected URL cannot navigate the WebView off `file://`.
- No assistant-ui in the product path (row 43); it remains in the window-shell spike as fallback evidence.

## Run with the shell

From the repo root, after a build and with `core/` on `PYTHONPATH` (or an installed companion):

```text
python -m shell --demo          # stand-in Claude + Contoso fake, offline (chat page)
python -m shell.workbench --demo   # Rune workbench (launch greeting → band + stages)
python -m shell.workbench --demo --force-splash   # show the ≥5s hover splash (demo)
python -m shell --profile path/to/endpoint.json
python -m shell.editor --source fake --auto
```

Windows WebView2 evidence stays separate; Linux offline checks cover the pages and the bridge contract.
