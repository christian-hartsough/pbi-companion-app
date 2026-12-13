#!/usr/bin/env python3
"""Original stereo bed: warm pads, light arp, soft kick. 48 kHz. No samples."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, lfilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RATE = 48000


def beats_total() -> tuple[float, float]:
    beats = (ROOT / "remotion" / "beats.ts").read_text(encoding="utf-8")
    # Read from vo_script scene ends to stay in lockstep with picture.
    script = json.loads((HERE / "vo_script.json").read_text(encoding="utf-8"))
    main = max(float(l["sceneEndSec"]) for l in script["main"])
    short = max(float(l["sceneEndSec"]) for l in script["short"])
    return main, short


def butter_low(data: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    b, a = butter(order, cutoff / (RATE / 2), btype="low")
    return lfilter(b, a, data)


def render(seconds: float) -> np.ndarray:
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    # A minor-ish pad
    pad = (
        0.18 * np.sin(2 * np.pi * 110.0 * t)
        + 0.12 * np.sin(2 * np.pi * 164.81 * t + 0.3)
        + 0.08 * np.sin(2 * np.pi * 261.63 * t + 0.7)
        + 0.05 * np.sin(2 * np.pi * 329.63 * t + 1.1)
    )
    pad = butter_low(pad, 1800)
    # Light arp (not a famous riff): slow pentatonic plucks
    freqs = np.array([220.0, 261.63, 329.63, 392.0, 329.63, 261.63])
    arp = np.zeros(n)
    step = int(0.5 * RATE)
    for i, f in enumerate(np.tile(freqs, int(np.ceil(seconds / 3)))):
        a0 = i * step
        a1 = min(n, a0 + int(0.22 * RATE))
        if a0 >= n:
            break
        tt = np.arange(a1 - a0) / RATE
        env = np.exp(-tt * 9) * (1 - np.exp(-tt * 80))
        arp[a0:a1] += 0.05 * np.sin(2 * np.pi * f * tt) * env
    # Soft kick every 2 beats ~ 90 BPM-ish, very quiet
    kick = np.zeros(n)
    interval = int(60 / 90 * 2 * RATE)
    for k0 in range(0, n, interval):
        k1 = min(n, k0 + int(0.18 * RATE))
        tt = np.arange(k1 - k0) / RATE
        env = np.exp(-tt * 18)
        freq = 90 * np.exp(-tt * 12)
        kick[k0:k1] += 0.07 * np.sin(2 * np.pi * freq * tt) * env
    mix = pad + arp + kick
    # Quiet first 6 s and last 5 s extra
    fade_in = np.clip(t / 1.4, 0, 1)
    fade_out = np.clip((seconds - t) / 2.8, 0, 1)
    duck_open = 0.45 + 0.55 * np.clip((t - 6.0) / 1.5, 0, 1)
    duck_end = 0.45 + 0.55 * np.clip((seconds - 5.0 - t) / 1.2, 0, 1)
    env = fade_in * fade_out * np.minimum(duck_open, duck_end)
    mix = mix * env
    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.7
    stereo = np.stack([mix, mix * 0.98], axis=1)
    return stereo.astype(np.float32)


def write(path: Path, seconds: float) -> None:
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, render(seconds), RATE, subtype="PCM_16")
    print(f"wrote {path} ({seconds:.3f}s)")


def main() -> int:
    audio = ROOT / "remotion" / "public" / "audio"
    if len(sys.argv) >= 4 and sys.argv[1] == "--write":
        write(Path(sys.argv[2]), float(sys.argv[3]))
        return 0
    main_s, short_s = beats_total()
    write(audio / "music.wav", main_s)
    write(audio / "music-short.wav", short_s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
