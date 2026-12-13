# Rune fun marketing video (T-44)

Remotion 4.0.286 product demo for a general audience. Independent of the enterprise pitch in `media-src/pitch-video/` (not in this branch). Picture is recreated from Arcane tokens and workbench chrome, not screen-recorded.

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

Contoso sample. Undo was demonstrated on a throwaway model. No invented customers, awards, installer, or savings metrics. End card is only `https://github.com/christian-hartsough/pbi-companion-app`.
