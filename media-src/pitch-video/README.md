# Pitch picture lock

Motion-graphic enterprise pitch for Rune. **v1** (`index.html`, `render.py`) is a silent picture lock. **v2** (`index-v2.html`, `build_v2.py`) adds Piper narration, tighter pacing, and a GitHub-only CTA. 24 fps, h264.

The buyer-facing script, shot list, and hand-off checklist are not in this repo. They travel with the rendered files. This folder is the picture source.

## Design

Followed the frontend-design skill, locked to Arcane dark tokens in [`interface/shared/tokens.css`](../../interface/shared/tokens.css): obsidian, graphite, frost, cyan. Cyan is the wires and the contact address. The governance wall is an even 4×2 grid because that beat stands in for a logo wall. The close is the one centered frame, so the address can be copied. Everything else is left-aligned, like the workbench.

Type is Segoe UI with Inter as the stand-in where Segoe is not installed, and Cascadia Mono for protocol labels and the lab ledger.

Mascot: [`interface/shared/rune-mascot-full.png`](../../interface/shared/rune-mascot-full.png). The R mark is knocked out of [`interface/shared/rune-logo-r-polished.png`](../../interface/shared/rune-logo-r-polished.png) at render time (the source file has a near-white page behind the emblem).

## What a frame is allowed to say

Claims are the ones already in the decision log and the 30 Nov 2026 Windows confirmation: one declared endpoint and no fallback, governance in the core (allowlist, approval, snapshot, audit), MCP over stdio to Microsoft's local server, the pywebview window through `expose()`, tier 1 as metadata, and the Throwaway measure update. The security beat also says what is not true yet: no SOC 2 or ISO report, no installer, and Microsoft's server may send its own usage data to Microsoft.

No customer, logo, savings number, or certification is invented. **v2** uses `github.com/christian-hartsough/pbi-companion-app` as the only CTA (v1 used a `.example` email placeholder).

## v2 (narrated, 64 s / 32 s)

Needs Chrome, Playwright, Pillow, **piper-tts**, and ffmpeg. No hosted TTS API keys were available on this VM; voice is **Piper `en_US-lessac-medium`** (see `narration-v2.json` for license note). Downloads the ONNX on first run into `voices/` (gitignored). No music bed.

```text
pip install playwright pillow piper-tts
python media-src/pitch-video/build_v2.py --cut main --layout wide --out /tmp/rune-pitch-main-v2.mp4 --vtt /tmp/rune-pitch-main-v2.vtt
python media-src/pitch-video/build_v2.py --cut short --layout wide --out /tmp/rune-pitch-short-v2.mp4 --vtt /tmp/rune-pitch-short-v2.vtt
python media-src/pitch-video/build_v2.py --cut main --layout square --out /tmp/rune-pitch-square-v2.mp4
```

`--silent-only` skips TTS and mux.

## v1 render (silent)

Needs Google Chrome on PATH, plus Playwright and Pillow. Playwright uses the system Chrome (`channel="chrome"`). No bundled browser download.

```text
pip install playwright pillow
python media-src/pitch-video/render.py --cut 90 --layout wide --out /tmp/rune-pitch-90s.mp4
python media-src/pitch-video/render.py --cut 60 --layout wide --out /tmp/rune-pitch-60s.mp4
python media-src/pitch-video/render.py --cut 90 --layout square --out /tmp/rune-pitch-90s-square.mp4
```

`--proof` writes a few PNG frames and does not encode. There is no audio track. A music bed was not mixed: this environment cannot produce one that is both truly acoustic and license-safe.

Rendered video stays out of git. `cache/` (the knocked-out mark) is gitignored.
