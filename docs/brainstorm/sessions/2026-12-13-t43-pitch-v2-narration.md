# Session: T-43 pitch v2 (narration + faster pace)

- **Date:** 2026-12-13 (America/New_York)
- **Workboard:** T-43 (continuation)
- **Decisions:** rows 97 (v1, unchanged intent), 98 (v2 narrated)
- **Frontend-design skill:** snappier easing, punchier hook copy, GitHub-only CTA

## What landed

- **v2 picture:** `media-src/pitch-video/index-v2.html` — 64 s main (hook 5, arch 17, wall 8, story 13, security 10, close 11), 32 s short (hook, wall, close). Cubic ease-out, shorter fades.
- **CTA:** `github.com/christian-hartsough/pbi-companion-app` on close card and architecture corner. No email placeholder.
- **Voice:** Piper `en_US-lessac-medium` via `piper-tts` (no cloud TTS secrets on the VM). Segments in `narration-v2.json`; mix in `build_v2.py` with `adelay` / `amix` / `loudnorm` (~−16 LUFS). No music.
- **Outputs (Project store, `-v2` names):** `rune-pitch-main-v2.mp4`, `rune-pitch-short-v2.mp4`, `rune-pitch-square-v2.mp4`, matching `.vtt`, `rune-pitch-poster-v2.png`. v1 files untouched.
- **Docs:** `docs/rune-pitch-video-script.md` in Project store updated with v2 VO + teleprompter for founder re-record.

## Checks

- Repo gates only (`validate_config`, `check_links`, `check_test_catalog`, `check_css_tokens`).
- ffprobe durations, extracted frames, audio stream present on v2 mp4s.

## Rebuild

```text
pip install playwright pillow piper-tts
cd media-src/pitch-video
python build_v2.py --cut main --layout wide --out /tmp/rune-pitch-main-v2.mp4 --vtt /tmp/main.vtt
```

Independent of app/core/shell code.