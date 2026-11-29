# 2026-11-29: WebView navigation hardening (after T-31 merge)

- **Outcome:** Security finding on merged T-31 fixed on a follow-up branch. Decision log row 50.
- **Verified on `main` @ merge:** product `index.html` had no CSP; `custom.ts` used `DOMPurify.sanitize(markdown.parse(...))` with default URI policy (live `https:` `<a href>`); `shell/chat.py` had no navigation/`loaded` guard.

## Fix (defense in depth)

1. `interface/chat/src/markdown.ts` — links as text; DOMPurify forbids `<a>` / `href`.
2. CSP on chat and editor `index.html` (same rules as strict); shell defaults to `--page strict`.
3. `shell/navigation.py` — `file://` allowlist under `interface/dist`; inject click/`window.open` guard on `loaded`.

## Tests

Offline: CSP presence, default strict, allowlist, guard injection, Node markdown safety script (no `<a href>`).
