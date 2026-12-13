#!/usr/bin/env python3
"""Kokoro ONNX VO. af_heart @ 0.94. Fail if a line ends within 0.3 s of scene end."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODELS = ROOT / "models"
if "--v6" in sys.argv:
    SCRIPT_NAME = "vo_script_v6.json"
elif "--v5" in sys.argv:
    SCRIPT_NAME = "vo_script_v5.json"
else:
    SCRIPT_NAME = "vo_script.json"
SCRIPT = json.loads((HERE / SCRIPT_NAME).read_text(encoding="utf-8"))
ONNX = MODELS / "kokoro-v1.0.onnx"
VOICES = MODELS / "voices-v1.0.bin"
PAD = 0.3
ENGINE = None


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd[:8]), "...")
    return subprocess.run(cmd, check=True, text=True, capture_output=True)


def kokoro():
    global ENGINE
    if ENGINE is None:
        from kokoro_onnx import Kokoro

        ENGINE = Kokoro(str(ONNX), str(VOICES))
    return ENGINE


def synth(text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
    samples, rate = kokoro().create(text, voice=voice, speed=speed)
    audio = np.asarray(samples, dtype=np.float32)
    # trim trailing silence
    thresh = 0.008
    idx = np.where(np.abs(audio) > thresh)[0]
    if len(idx):
        audio = audio[: idx[-1] + int(0.08 * rate)]
    return audio, int(rate)


def trial() -> None:
    line = SCRIPT["trialLine"]
    out_dir = HERE / "vo" / "trial"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"3-voice trial on: {line!r}")
    for spec in SCRIPT["trialVoices"]:
        audio, rate = synth(line, spec["name"], spec["speed"])
        path = out_dir / f"{spec['name']}-{spec['speed']}.wav"
        sf.write(path, audio, rate)
        print(f"  {spec['name']} @{spec['speed']}: {len(audio)/rate:.3f}s -> {path.name}")
    print("Keeping af_heart @ 0.94 (playbook default; trial files are in audio/vo/trial/).")


def mix_cut(
    cut: str,
    lines: list[dict],
    dest_name: str,
    *,
    reuse_from: Path | None = None,
    resynth_ids: set[str] | None = None,
) -> dict:
    voice = SCRIPT["voice"]
    speed = SCRIPT["speed"]
    vo_dir = HERE / "vo" / cut
    vo_dir.mkdir(parents=True, exist_ok=True)
    segs = []
    fail = []
    inputs: list[str] = []
    filters = []
    for i, line in enumerate(lines):
        wav = vo_dir / f"{line['id']}.wav"
        reuse = (
            reuse_from
            and resynth_ids is not None
            and line["id"] not in resynth_ids
            and (reuse_from / f"{line['id']}.wav").exists()
        )
        if reuse:
            src = reuse_from / f"{line['id']}.wav"
            audio, rate = sf.read(src, dtype="float32")
            if audio.ndim > 1:
                audio = audio[:, 0]
            sf.write(wav, audio, rate)
        else:
            audio, rate = synth(line["text"], voice, speed)
            sf.write(wav, audio, rate)
        dur = len(audio) / rate
        start = float(line["startSec"])
        end = start + dur
        scene_end = float(line["sceneEndSec"])
        limit = scene_end - PAD
        rec = {
            **line,
            "durationSec": round(dur, 3),
            "endSec": round(end, 3),
            "limitSec": round(limit, 3),
            "wav": str(wav.relative_to(ROOT)),
            "resynth": not reuse,
        }
        segs.append(rec)
        if end > limit:
            fail.append(
                f"{line['id']}: end {end:.3f}s > sceneEnd-0.3 {limit:.3f}s (scene {line['scene']})"
            )
        delay_ms = int(round(start * 1000))
        inputs += ["-i", str(wav)]
        filters.append(
            f"[{i}:a]aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[a{i}]"
        )
    if fail:
        print("VO OVERRUN (shorten the line or extend the scene):")
        print("\n".join(fail))
        (vo_dir / "segments.json").write_text(json.dumps(segs, indent=2) + "\n")
        raise SystemExit(1)
    total = max(float(l["sceneEndSec"]) for l in lines)
    mix_map = "".join(f"[a{i}]" for i in range(len(lines)))
    filters.append(
        f"{mix_map}amix=inputs={len(lines)}:normalize=0:duration=longest,"
        f"apad=pad_dur=0,atrim=0:{total:.3f},aresample=48000,"
        f"aformat=sample_fmts=fltp:channel_layouts=stereo[out]"
    )
    dest = ROOT / "remotion" / "public" / "audio" / dest_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[out]",
            str(dest),
        ]
    )
    payload = {"cut": cut, "voice": f"{voice}@{speed}", "totalSec": total, "segments": segs}
    (vo_dir / "segments.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(f"wrote {dest} ({total:.3f}s, {len(segs)} lines)")
    return payload


def main() -> int:
    if not ONNX.exists() or not VOICES.exists():
        print("Missing Kokoro models in media-src/fun-video/models/")
        return 1
    if "--trial" in sys.argv or "--trial-only" in sys.argv:
        trial()
        if "--trial-only" in sys.argv:
            return 0
    if "--v6" in sys.argv:
        # Only re-synth lines that dropped "okay" / "live"; reuse the rest of the v5 takes.
        changed = {"hook", "standards", "outro"}
        mix_cut(
            "v6",
            SCRIPT["main"],
            "vo-v6.wav",
            reuse_from=HERE / "vo" / "v5",
            resynth_ids=changed,
        )
        mix_cut(
            "v6-short",
            SCRIPT["short"],
            "vo-v6-short.wav",
            reuse_from=HERE / "vo" / "v5-short",
            resynth_ids=changed,
        )
        return 0
    if "--v5" in sys.argv:
        mix_cut("v5", SCRIPT["main"], "vo-v5.wav")
        mix_cut("v5-short", SCRIPT["short"], "vo-v5-short.wav")
        return 0
    mix_cut("main", SCRIPT["main"], "vo.wav")
    mix_cut("short", SCRIPT["short"], "vo-short.wav")
    return 0


if __name__ == "__main__":
    sys.exit(main())
