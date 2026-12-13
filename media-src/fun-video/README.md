# Rune fun marketing video (T-44)

Remotion 4.0.286 film for a general audience. Independent of the enterprise pitch in `media-src/pitch-video/` (not in this branch).

v1–v4 recreate the workbench in Remotion. **v5 is footage of the real workbench** (Playwright, offline, the UI the shell serves). Remotion cuts the clips and draws callouts. A scrub in `capture/record.mjs` hides the Demo badge and the word Contoso for the recording only. It is not product behavior.

Layout follows the marketing playbook, rooted here instead of `tvc/`:

```text
media-src/fun-video/
  remotion/          compositions, scenes, theme (FPS=30)
  remotion/public/   images (copied from interface/shared) + generated audio
  audio/             VO script, Kokoro generator, music, mix
  out/               versioned mp4s (gitignored)
```

## Versions (never overwrite)

| File | What |
|---|---|
| `out/product-demo-skeleton.mp4` | Beat cards only |
| `out/product-demo-v1.mp4` | Picture, no captions, no VO |
| `out/product-demo-v2.mp4` | Picture + caption bar |
| `out/product-demo-v3.mp4` | Picture + captions + VO + music (shipped) |
| `out/product-demo-short-v3.mp4` | ~31.5 s cut from the same beats |
| `out/product-demo-square-v3.mp4` | 1080×1080 crop of the main v3 picture (captions clipped; kept) |
| `out/product-demo-square-v4.mp4` | Same crop with captions drawn on the square frame |
| `out/product-demo-v5.mp4` | Real workbench footage + callouts + VO + music (shipped picture) |
| `out/product-demo-short-v5.mp4` | ~30.1 s: hook, Model, Code, outro |
| `out/product-demo-square-v5.mp4` | 1080×1080 center crop; callouts drawn on the square |
| `out/product-demo-v6.mp4` | Same picture as v5; VO without opening "Okay" / spoken "live" |
| `out/product-demo-short-v6.mp4` | Short cut with the same VO fixes |
| `out/product-demo-square-v6.mp4` | Square cut with the same VO fixes |

## v5 capture and render

Build the workbench, record one take, then render. Do not overwrite v1–v4 outputs.

```text
cd interface && npm ci && npm run build
cd ../media-src/fun-video
npm ci
npx playwright install ffmpeg
node capture/record.mjs --take
ffmpeg -y -i capture/out/take.webm -an -r 30 -c:v libx264 -pix_fmt yuv420p -crf 16 remotion/public/footage/take.mp4
python3 audio/generate_vo.py --v5
python3 audio/generate_music.py --write remotion/public/audio/music-v5.wav 75
python3 audio/generate_music.py --write remotion/public/audio/music-v5-short.wav 30.1
# Then the same sidechain + loudnorm as audio/mix_bed.sh, totals 75 and 30.1,
# writing soundtrack-v5.wav and soundtrack-v5-short.wav (do not clobber soundtrack.wav).
npm run render:v5
npm run render:short-v5
npm run render:square-v5
```

The take must show Model tables, fields, and relationship lines. If that stage cannot render, stop and say why. Do not draw a fake diagram.

Shipped mp4s are copied to the Project store `media/` folder. They are not committed.

## Render

Needs Node 18+, ffmpeg, Chrome/Chromium, Python 3.11+, `kokoro-onnx`, `soundfile`, `numpy`, `scipy`. Kokoro models (gitignored) from [kokoro-onnx model-files-v1.0](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx) and `voices-v1.0.bin`.

```text
cd media-src/fun-video
npm ci
python3 audio/generate_vo.py --trial-only   # 3-voice trial; keep af_heart @ 0.94
python3 audio/generate_vo.py                # fails if a line ends within 0.3 s of a cut
python3 audio/generate_music.py
bash audio/mix_bed.sh
npm run render:skeleton
npm run render:v1
npm run render:v2
npm run render:v3
npm run render:short
npm run render:square
```

Voice is Kokoro ONNX `af_heart` at speed **0.94** only. Music is an original numpy/scipy bed. Mix uses `amix=normalize=0`, sidechain ducking, loudnorm **−16 LUFS**.

## Honest claims

v1–v4 talk about a Contoso sample and qualify undo as a throwaway-model demonstration. v5 does not. v5 voice, captions, and callouts talk about the app. Undo is only what the Code stage shows (draft, then undo). No invented customers, awards, installer, or savings metrics. End card is only `github.com/christian-hartsough/pbi-companion-app`.
