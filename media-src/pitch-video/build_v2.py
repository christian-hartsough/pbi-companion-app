#!/usr/bin/env python3
"""Render Rune pitch v2 (picture + Piper voiceover) and mux to h264."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import wave
from pathlib import Path

from piper import PiperVoice
from playwright.sync_api import sync_playwright

from render import CACHE, FPS, LOGO_SRC, ROOT, encode, free_port, knockout_logo, render_frames, serve

HERE = Path(__file__).resolve().parent
NARRATION = HERE / "narration-v2.json"
VOICE_DIR = HERE / "voices"
VOICE_ONNX = VOICE_DIR / "en_US-lessac-medium.onnx"
AUDIO_WORK = HERE / "audio-v2"

CUT_FRAMES = {"main": 64 * FPS, "short": 32 * FPS}
VOICE_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/"
)


def wav_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def ensure_voice() -> None:
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    if VOICE_ONNX.is_file():
        return
    import urllib.request

    for name in ("en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx.json"):
        dest = VOICE_DIR / name
        print(f"downloading {name}", flush=True)
        urllib.request.urlretrieve(VOICE_URL + name, dest)


def synthesize_segment(voice: PiperVoice, text: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest), "wb") as wf:
        voice.synthesize_wav(text, wf)


def fit_segment(src: Path, dest: Path, max_duration: float) -> None:
    dur = wav_duration(src)
    if dur <= max_duration:
        shutil.copy(src, dest)
        return
    tempo = min(dur / max(max_duration - 0.04, 0.5), 2.2)
    filters: list[str] = []
    remaining = dur / max_duration
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    filters.append(f"atempo={remaining:.5f}")
    chain = ",".join(filters)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(src),
            "-af", chain,
            str(dest),
        ],
        check=True,
    )


def build_voice_track(cut: str, spec: dict, voice: PiperVoice) -> Path:
    cut_spec = spec["cuts"][cut]
    total = cut_spec["duration_sec"]
    work = AUDIO_WORK / cut
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    delayed: list[Path] = []
    for index, seg in enumerate(cut_spec["segments"]):
        raw = work / f"seg-{index:02d}-raw.wav"
        fitted = work / f"seg-{index:02d}.wav"
        max_dur = seg["scene_end"] - seg["start"]
        print(f"  vo seg {index}: synthesize", flush=True)
        synthesize_segment(voice, seg["text"], raw)
        print(f"  vo seg {index}: fit", flush=True)
        fit_segment(raw, fitted, max_dur)
        start_ms = int(seg["start"] * 1000)
        delayed_path = work / f"seg-{index:02d}-delayed.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(fitted),
                "-af", f"adelay={start_ms}|{start_ms}",
                str(delayed_path),
            ],
            check=True,
        )
        delayed.append(delayed_path)

    inputs = sum((["-i", str(p)] for p in delayed), [])
    mix_filter = "".join(f"[{i}:a]" for i in range(len(delayed))) + f"amix=inputs={len(delayed)}:duration=longest:dropout_transition=0[m]"
    mixed = work / "vo-mix.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", mix_filter, "-map", "[m]", str(mixed)],
        check=True,
    )
    final = work / "vo-normalized.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(mixed),
            "-af", f"apad=pad_dur={total},loudnorm=I=-16:TP=-1.5:LRA=11",
            "-t", str(total),
            str(final),
        ],
        check=True,
    )
    return final


def render_silent(cut: str, layout: str, out: Path) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    knockout_logo(LOGO_SRC, CACHE / "rune-mark.png")
    port = free_port()
    serve(port)
    width, height = (1080, 1080) if layout == "square" else (1920, 1080)
    url = f"http://127.0.0.1:{port}/media-src/pitch-video/index-v2.html"
    frames = CUT_FRAMES[cut]
    work = out.parent / f".frames-v2-{cut}-{layout}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-dev-shm-usage", "--hide-scrollbars", "--force-device-scale-factor=1"],
        )
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(url, wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.evaluate("() => document.body.classList.add(%s)" % ("'square'" if layout == "square" else "'wide'"))
        render_frames(page, cut, list(range(frames)), work, png=False)
    encode(work, out, frames)
    shutil.rmtree(work)


def mux(video: Path, audio: Path, out: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(video),
            "-i", str(audio),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            str(out),
        ],
        check=True,
    )


def build_cut(cut: str, layout: str, out: Path, spec: dict, voice: PiperVoice) -> None:
    silent = out.with_suffix(".silent.mp4")
    render_silent(cut, layout, silent)
    print("building voice track", flush=True)
    audio = build_voice_track(cut, spec, voice)
    print("muxing", flush=True)
    mux(silent, audio, out)
    silent.unlink(missing_ok=True)
    print(f"wrote {out}", flush=True)
    os._exit(0)


def write_vtt(cut: str, spec: dict, out: Path) -> None:
    lines = ["WEBVTT", ""]
    for seg in spec["cuts"][cut]["segments"]:
        start = seg["start"]
        end = min(seg["scene_end"], spec["cuts"][cut]["duration_sec"] - 0.1)

        def stamp(sec: float) -> str:
            h = int(sec // 3600)
            m = int((sec % 3600) // 60)
            s = sec % 60
            return f"{h:02d}:{m:02d}:{s:06.3f}"

        text = seg["text"].replace("\n", " ")
        lines.append(f"{stamp(start)} --> {stamp(end)}")
        lines.append(text)
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Rune pitch v2 with narration")
    parser.add_argument("--cut", choices=("main", "short"), default="main")
    parser.add_argument("--layout", choices=("wide", "square"), default="wide")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--vtt", type=Path, help="Optional WebVTT path")
    parser.add_argument("--silent-only", action="store_true")
    args = parser.parse_args()

    spec = json.loads(NARRATION.read_text(encoding="utf-8"))
    if args.silent_only:
        render_silent(args.cut, args.layout, args.out)
        print(f"wrote {args.out}", flush=True)
        os._exit(0)

    ensure_voice()
    voice = PiperVoice.load(VOICE_ONNX)
    if args.vtt:
        write_vtt(args.cut, spec, args.vtt)
    build_cut(args.cut, args.layout, args.out, spec, voice)


if __name__ == "__main__":
    main()