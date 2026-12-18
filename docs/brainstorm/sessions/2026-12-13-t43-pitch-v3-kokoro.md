# Session: T-43 pitch v3 (Kokoro af_heart, no stretch)

- **Date:** 2026-12-13 (America/New_York)
- **Workboard:** T-43 (continuation)
- **Decisions:** row 99

## What landed

- **Script:** value-led coworker lines (trust AI near a real model, see the change, undo, keys/data stay put, one approved model, no surprises). Jargon kept on-screen only.
- **Voice:** Kokoro ONNX `af_heart` speed **0.94** lang **en-us**. Trial vs `af_bella` 0.96 / `am_adam` 0.98; kept heart. Piper not used.
- **Mix:** trim trailing silence; ffmpeg `adelay` + `amix=normalize=0`; generator **fails** if a line ends after scene end − 0.3 s; **no `atempo`**. Picture follows VO. Original pad/arp/kick bed, ducked, loudnorm **−16 LUFS**.
- **Outputs (Project store, `-v3`):** `rune-pitch-main-v3.mp4` (57.8 s), `rune-pitch-short-v3.mp4` (31.5 s), `rune-pitch-square-v3.mp4`, VTTs, poster. v1/v2 untouched.
- **CTA:** GitHub repo only.

## Rebuild

```text
pip install playwright pillow kokoro-onnx soundfile numpy
python media-src/pitch-video/build_v3.py --cut main --layout wide --out /tmp/rune-pitch-main-v3.mp4 --vtt /tmp/main.vtt
```

Independent of app/core/shell.
