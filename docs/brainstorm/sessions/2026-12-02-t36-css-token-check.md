# Session: T-36 CSS token gate + History previews

- **Date:** 2026-12-02 (America/New_York)
- **Workboard:** T-36
- **Decision:** row 76
- **Base:** stacked after #23 (`cursor/arcane-minimalism-theme-927b`)

## What landed

1. `tools/check_css_tokens.py` — fails when `interface/**/*.css` (except `shared/tokens.css`) uses raw hex/rgb/hsl without an allowlist row.
2. `tools/css_raw_color_allowlist.txt` — documented exception format; legacy `chat.css` / `editor-page.css` whole-file allow for now.
3. Workbench CSS converted onto expanded `--rune-*` tokens (shadows, scrims, status inks, on-accent).
4. Wired into `.github/workflows/checks.yml`, `CLAUDE.md`, workboard R-07, and the PR-checks automation prompt.
5. History stage Contoso phone screenshots in the Project store (dark + light).

## Exceptions

Prefer a token. To allow a literal: append  
`path.css | #rrggbb-or-rgba(...) | short why`  
(or `path.css | * | why` for a whole legacy file), then re-run `python tools/check_css_tokens.py`.

## Merge order

After #23. Independent of other open stacks once #23 is in.
