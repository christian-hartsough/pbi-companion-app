# Session: T-43 pitch picture lock

- **Date:** 2026-12-13 (America/New_York)
- **Workboard:** T-43
- **Decision:** row 96
- **Frontend-design skill:** applied to the motion-graphic direction (Arcane tokens, cyan only on wires and the address, left-aligned workbench layout, one centered close card)

## What this is

A silent 24 fps h264 picture lock for a first-draft enterprise pitch. Six beats on the 90-second cut: hook, architecture, governance wall, lab story, security, close. The 60-second cut drops security and shortens the other beats so the file is 60.0 seconds. A 1080×1080 cut uses the 90-second clock.

No founder on camera, no customer logos, no SOC 2 or ISO mark, no stock footage, no AI voice, no music. A truly acoustic, license-safe bed could not be produced on this machine, so the track is silent. Christian records voice. Hook and close are plates for that shoot.

## What the picture claims

Only things already in the repo: one declared endpoint and no fallback, the core choke point (allowlist, approval, snapshot, audit), MCP over stdio to Microsoft's local Modeling MCP server, the pywebview window through `expose()`, tier 1 as metadata, and the 30 Nov 2026 Throwaway confirmation (Fact[Test Value 2], 5 to 7, undo to 5, drift refuse at 6). The security card also says what is absent: no SOC 2 or ISO report, no installer, and Microsoft's server may send its own usage data to Microsoft.

The contact string is `hello@pbi-companion.example`. The on-screen name is Christian, as a credit to confirm.

## Design choices worth keeping

- Palette is the dark Arcane set in `interface/shared/tokens.css`. No second palette.
- The wall is a flat 4×2 of equal cells (4-frame stagger, then a hold past 6 seconds) because that beat replaces a logo wall. Cells are not ranked.
- Protocol labels sit in the gaps: local model engine, MCP over stdio, expose() bridge, HTTPS one host. The model never connects to Desktop except through the core and the MCP server.
- The R mark is a flood-fill knockout of `rune-logo-r-polished.png` (near-white page behind the emblem). The mascot is `rune-mascot-full.png`. Both are referenced, not copied.

## Left alone

- Rendered mp4s are not committed. Source is `media-src/pitch-video/`.
- No app, core, or shell code. This change does not stack on other product work.
- 9:16 was not made. ProRes was not made.
- Segoe UI was not on the render machine. Inter drew the type. Re-render on Windows if the letters must be Segoe.

## Checks

Repo gates only. `core/` and `shell/` were not changed, so their pytest suites were not run.

## Optional re-render

Not required to run the app. Needs Chrome, Playwright, Pillow, and ffmpeg. Copy this block only when re-rendering.

```text
pip install playwright pillow
python media-src/pitch-video/render.py --cut 90 --layout wide --out /tmp/rune-pitch-90s.mp4
python media-src/pitch-video/render.py --cut 60 --layout wide --out /tmp/rune-pitch-60s.mp4
python media-src/pitch-video/render.py --cut 90 --layout square --out /tmp/rune-pitch-90s-square.mp4
```
