#!/usr/bin/env python3
"""Render Rune pitch v3: Kokoro af_heart @ 0.94, playbook 5.5–5.9 mix."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from playwright.sync_api import sync_playwright

from render import CACHE, FPS, LOGO_SRC, ROOT, encode, free_port, knockout_logo, render_frames, serve

HERE = Path(__file__).resolve().parent
NARRATION = HERE / "narration-v3.json"
VOICE_DIR = HERE / "voices"
MODEL_ONNX = VOICE_DIR / "kokoro-v1.0.onnx"
VOICES_BIN = VOICE_DIR / "voices-v1.0.bin"
AUDIO_WORK = HERE / "audio-v3"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
SILENCE_THRESH = 10 ** (-30 / 20)  # -30 dB, playbook 5.9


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


def ensure_kokoro_files() -> None:
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    for name, dest in (("kokoro-v1.0.onnx", MODEL_ONNX), ("voices-v1.0.bin", VOICES_BIN)):
        if dest.is_file() and dest.stat().st_size > 1_000_000:
            continue
        print(f"downloading {name}", flush=True)
        urllib.request.urlretrieve(RELEASE + name, dest)


def trim_trailing_silence(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    mag = np.abs(audio)
    above = np.where(mag > SILENCE_THRESH)[0]
    if above.size == 0:
        return audio[: max(int(0.05 * sample_rate), 1)]
    pad = int(0.06 * sample_rate)
    end = min(len(audio), int(above[-1]) + pad)
    start = max(0, int(above[0]) - int(0.015 * sample_rate))
    return audio[start:end]


def synthesize_line(kokoro: Kokoro, text: str, dest: Path, voice: str, speed: float, lang: str) -> float:
    dest.parent.mkdir(parents=True, exist_ok=True)
    audio, sample_rate = kokoro.create(
        text,
        voice=voice,
        speed=speed,
        lang=lang,
        sentence_pause=0.28,
        clause_pause=0.12,
        trim=True,
    )
    audio = trim_trailing_silence(np.asarray(audio, dtype=np.float32), sample_rate)
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if peak >= 0.999:
        raise SystemExit(f"clipping in {dest.name}: peak={peak:.4f}")
    sf.write(str(dest), audio, sample_rate)
    return len(audio) / float(sample_rate)


def trial_voices(kokoro: Kokoro, work: Path) -> None:
    line = "Let your team use AI on a real Power BI model, and still stay in charge."
    trials = (("af_heart", 0.94), ("af_bella", 0.96), ("am_adam", 0.98))
    report = []
    for voice, speed in trials:
        path = work / f"trial-{voice}.wav"
        dur = synthesize_line(kokoro, line, path, voice, speed, "en-us")
        data, _ = sf.read(str(path), dtype="float32")
        peak = float(np.max(np.abs(data)))
        rms = float(np.sqrt(np.mean(np.square(data))))
        report.append({"voice": voice, "speed": speed, "dur": round(dur, 3), "peak": round(peak, 4), "rms": round(rms, 4)})
        print(f"  trial {voice}@{speed}: dur={dur:.2f}s peak={peak:.3f} rms={rms:.3f}", flush=True)
    (work / "voice-trial.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    heart = next(r for r in report if r["voice"] == "af_heart")
    if heart["peak"] >= 0.999:
        raise SystemExit("af_heart clipped on trial line; not using a substitute mid-film")


def mix_vo_adelay(lines: list[dict], total: float, dest: Path) -> None:
    cmd: list[str] = ["ffmpeg", "-y", "-loglevel", "error"]
    filters: list[str] = []
    for i, line in enumerate(lines):
        cmd += ["-i", str(line["path"])]
        ms = int(round(line["start"] * 1000))
        filters.append(f"[{i}:a]aformat=channel_layouts=stereo,adelay={ms}|{ms}[d{i}]")
    mix_in = "".join(f"[d{i}]" for i in range(len(lines)))
    filters.append(
        f"{mix_in}amix=inputs={len(lines)}:normalize=0:duration=longest,"
        f"apad=pad_dur=0,atrim=0:{total:.6f},aresample=48000,"
        "aformat=sample_fmts=fltp:channel_layouts=stereo[vo]"
    )
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vo]", str(dest)]
    subprocess.run(cmd, check=True)


def generate_music(total: float, dest: Path, sample_rate: int = 48000) -> None:
    n = int(round(total * sample_rate))
    t = np.linspace(0.0, total, n, endpoint=False)
    pad = (
        0.07 * np.sin(2 * np.pi * 110.0 * t)
        + 0.045 * np.sin(2 * np.pi * 164.81 * t)
        + 0.03 * np.sin(2 * np.pi * 220.0 * t)
    )
    pad *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.07 * t)
    notes = [196.0, 220.0, 261.63, 293.66, 329.63]
    arp = np.zeros(n)
    step = int(0.5 * sample_rate)
    for i, start in enumerate(range(0, n, step)):
        freq = notes[i % len(notes)]
        end = min(n, start + int(0.18 * sample_rate))
        sl = slice(start, end)
        env = np.hanning(end - start)
        arp[sl] += 0.035 * env * np.sin(2 * np.pi * freq * t[sl])
    kick = np.zeros(n)
    bar = int(2.0 * sample_rate)
    for start in range(0, n, bar):
        end = min(n, start + int(0.08 * sample_rate))
        tau = np.linspace(0.0, 0.08, end - start, endpoint=False)
        kick[start:end] += 0.12 * np.exp(-tau * 28) * np.sin(2 * np.pi * 48 * tau)
    mix = pad + arp + kick
    fade_in = min(int(1.4 * sample_rate), n)
    fade_out = min(int(2.8 * sample_rate), n)
    mix[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    mix[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    quiet = np.ones(n)
    q0 = min(int(6.0 * sample_rate), n)
    q1 = min(int(5.0 * sample_rate), n)
    quiet[:q0] *= np.linspace(0.35, 1.0, q0)
    quiet[-q1:] *= np.linspace(1.0, 0.28, q1)
    mix *= quiet
    peak = float(np.max(np.abs(mix))) or 1.0
    mix = mix * (0.7 / peak)
    stereo = np.stack([mix, mix * 0.97], axis=1)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(dest), stereo.astype(np.float32), sample_rate)


def mix_soundtrack(music: Path, vo: Path, total: float, dest: Path) -> None:
    filt = (
        f"[1:a]apad=whole_dur={total:.6f},atrim=0:{total:.6f},asplit=2[vo][sc];"
        f"[0:a]atrim=0:{total:.6f},volume=0.5[mus];"
        "[mus][sc]sidechaincompress=threshold=0.02:ratio=8:attack=12:release=320[ducked];"
        "[ducked][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(music), "-i", str(vo),
            "-filter_complex", filt, "-map", "[out]", "-ar", "48000",
            str(dest),
        ],
        check=True,
    )


def build_voice_track(cut: str, spec: dict, kokoro: Kokoro) -> tuple[Path, list[dict], float]:
    cut_spec = spec["cuts"][cut]
    voice_id = spec["voice"]["id"]
    speed = float(spec["voice"]["speed"])
    lang = spec["voice"].get("lang", "en-us")
    lead = float(spec["lead_in_sec"])
    line_gap = float(spec["line_gap_sec"])
    guard = float(spec["end_guard_sec"])
    tail = float(spec["tail_sec"])
    work = AUDIO_WORK / cut
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    if cut == "main":
        trial_voices(kokoro, work)

    placed: list[dict] = []
    timed_scenes: list[dict] = []
    scene_start = 0.0
    line_index = 0

    for scene in cut_spec["scenes"]:
        t = scene_start + (lead if scene_start == 0.0 else 0.08)
        scene_lines = []
        for text in scene["lines"]:
            path = work / f"line-{line_index:02d}-{scene['id']}.wav"
            print(f"  vo {cut} {scene['id']} L{line_index}: synthesize @ {speed} (no stretch)", flush=True)
            dur = synthesize_line(kokoro, text, path, voice_id, speed, lang)
            start = t
            end = start + dur
            row = {
                "id": f"{scene['id']}-{line_index:02d}",
                "scene": scene["id"],
                "text": text,
                "start": round(start, 3),
                "end": round(end, 3),
                "dur": round(dur, 3),
                "path": path,
            }
            placed.append(row)
            scene_lines.append(row)
            t = end + line_gap
            line_index += 1
        last_end = scene_lines[-1]["end"]
        min_sec = float(scene.get("min_sec", 0))
        scene_end = max(scene_start + min_sec, last_end + guard + 0.08)
        if scene is cut_spec["scenes"][-1]:
            scene_end = max(scene_end, last_end + tail)
        for row in scene_lines:
            limit = scene_end - guard
            if row["end"] > limit + 1e-3:
                raise SystemExit(
                    f"VO overrun: {row['id']} ends {row['end']:.3f}s > "
                    f"scene {scene['id']} end {scene_end:.3f}s minus {guard}s "
                    f"(limit {limit:.3f}s). Extend the scene; do not stretch."
                )
            row["scene_end"] = round(scene_end, 3)
        timed_scenes.append(
            {
                "scene": scene["id"],
                "start": round(scene_start, 3),
                "scene_end": round(scene_end, 3),
                "audio_end": round(last_end, 3),
                "text": " ".join(scene["lines"]),
                "lines": [{k: v for k, v in r.items() if k != "path"} for r in scene_lines],
            }
        )
        scene_start = scene_end

    frames = int(round(scene_start * FPS))
    total = frames / FPS
    timed_scenes[-1]["scene_end"] = round(total, 3)
    vo_raw = work / "vo.wav"
    mix_vo_adelay(
        [{"path": r["path"], "start": r["start"]} for r in placed],
        total,
        vo_raw,
    )
    music = work / "music.wav"
    generate_music(total, music)
    final = work / "soundtrack.wav"
    mix_soundtrack(music, vo_raw, total, final)
    return final, timed_scenes, total


def beats_for_page(timed: list[dict]) -> list[list]:
    return [
        [row["scene"], round(row["start"], 4), round(row["scene_end"] - row["start"], 4)]
        for row in timed
    ]


def render_silent(cut: str, layout: str, out: Path, frames: int, beats: list[list]) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    knockout_logo(LOGO_SRC, CACHE / "rune-mark.png")
    port = free_port()
    serve(port)
    width, height = (1080, 1080) if layout == "square" else (1920, 1080)
    url = f"http://127.0.0.1:{port}/media-src/pitch-video/index-v3.html"
    work = Path(tempfile.mkdtemp(prefix=f"frames-v3-{cut}-{layout}-"))
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--disable-dev-shm-usage", "--hide-scrollbars", "--force-device-scale-factor=1"],
            )
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            page.goto(url, wait_until="networkidle")
            page.evaluate("() => document.fonts.ready")
            page.evaluate(
                "(arg) => { document.body.classList.add(arg.layout); window.PITCH_BEATS = arg.beats; }",
                {"layout": "square" if layout == "square" else "wide", "beats": beats},
            )
            render_frames(page, cut, list(range(frames)), work, png=False)
            page.close()
            browser.close()
        encode(work, out, frames)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def mux(video: Path, audio: Path, out: Path) -> None:
    tmp = out.with_suffix(".mux.tmp.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(video),
            "-i", str(audio),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000",
            "-ac", "2",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            "-movflags", "+faststart",
            str(tmp),
        ],
        check=True,
    )
    tmp.replace(out)


def write_vtt(timed: list[dict], total: float, out: Path) -> None:
    def stamp(sec: float) -> str:
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = sec % 60
        return f"{h:02d}:{m:02d}:{s:06.3f}"

    lines = ["WEBVTT", ""]
    for scene in timed:
        for row in scene.get("lines", [scene]):
            end = min(row["end"] + 0.04, total - 0.04)
            lines.append(f"{stamp(row['start'])} --> {stamp(end)}")
            lines.append(row["text"].replace("\n", " "))
            lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")


def silencedetect(path: Path) -> str:
    result = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", "silencedetect=noise=-30dB:d=0.2", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    return result.stderr


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Rune pitch v3 (Kokoro af_heart @ 0.94)")
    parser.add_argument("--cut", choices=("main", "short"), default="main")
    parser.add_argument("--layout", choices=("wide", "square"), default="wide")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--vtt", type=Path, help="Optional WebVTT path")
    parser.add_argument("--timed", type=Path, help="Write measured scene clocks as JSON")
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--reuse-audio", type=Path, help="Reuse soundtrack.wav")
    parser.add_argument("--beats-json", type=Path, help="Beats JSON from a prior audio-only run")
    args = parser.parse_args()

    spec = json.loads(NARRATION.read_text(encoding="utf-8"))
    ensure_kokoro_files()

    if args.reuse_audio and args.beats_json:
        audio = args.reuse_audio
        payload = json.loads(args.beats_json.read_text(encoding="utf-8"))
        timed = payload["timed"]
        total = float(payload["duration_sec"])
    else:
        kokoro = Kokoro(str(MODEL_ONNX), str(VOICES_BIN))
        audio, timed, total = build_voice_track(args.cut, spec, kokoro)
        if args.timed:
            args.timed.write_text(
                json.dumps(
                    {
                        "duration_sec": total,
                        "timed": timed,
                        "beats": beats_for_page(timed),
                        "voice": spec["voice"],
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        detect = silencedetect(AUDIO_WORK / args.cut / "vo.wav")
        ends = [ln for ln in detect.splitlines() if "silence_start" in ln or "silence_end" in ln]
        print("silencedetect (sample):", *ends[:8], sep="\n  ", flush=True)
        if args.audio_only:
            print(f"wrote {audio} duration={total:.3f}", flush=True)
            os._exit(0)

    frames = int(round(total * FPS))
    beats = beats_for_page(timed)
    if args.vtt:
        write_vtt(timed, total, args.vtt)
    silent = Path("/tmp") / f"rune-pitch-{args.cut}-{args.layout}-v3.silent.mp4"
    print(f"rendering {frames} frames ({total:.3f}s) beats={beats}", flush=True)
    render_silent(args.cut, args.layout, silent, frames, beats)
    print("muxing", flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    mux(silent, audio, args.out)
    silent.unlink(missing_ok=True)
    print(f"wrote {args.out}", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
