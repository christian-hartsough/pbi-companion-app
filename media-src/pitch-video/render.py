#!/usr/bin/env python3
"""Render the Rune pitch picture lock (1920x1080 or 1080x1080, 24 fps, h264).

Picture lock is silent. Founder voice is recorded later. This machine cannot
produce a truly acoustic, license-safe music bed, so no score is mixed in.

Requires Google Chrome and Playwright (channel=\"chrome\", no bundled browser).
"""

from __future__ import annotations

import argparse
import http.server
import os
import socket
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGE = Path(__file__).resolve().parent / "index.html"
LOGO_SRC = ROOT / "interface" / "shared" / "rune-logo-r-polished.png"
CACHE = Path(__file__).resolve().parent / "cache"
FPS = 24

CUT_FRAMES = {"90": 90 * FPS, "60": 60 * FPS}


def knockout_logo(src: Path, dest: Path) -> None:
    """Flood-fill the near-white page behind the R emblem so it sits on obsidian."""
    image = Image.open(src).convert("RGBA")
    width, height = image.size
    pixels = image.load()

    def is_background(x: int, y: int) -> bool:
        red, green, blue, _alpha = pixels[x, y]
        return red > 236 and green > 236 and blue > 236 and abs(red - green) < 18 and abs(green - blue) < 18

    seen = bytearray(width * height)
    stack = [(x, 0) for x in range(width)] + [(x, height - 1) for x in range(width)]
    stack += [(0, y) for y in range(height)] + [(width - 1, y) for y in range(height)]
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= width or y >= height:
            continue
        index = y * width + x
        if seen[index]:
            continue
        seen[index] = 1
        if not is_background(x, y):
            continue
        red, green, blue, _alpha = pixels[x, y]
        pixels[x, y] = (red, green, blue, 0)
        stack.append((x + 1, y))
        stack.append((x - 1, y))
        stack.append((x, y + 1))
        stack.append((x, y - 1))

    min_x, min_y, max_x, max_y = width, height, 0, 0
    for y in range(height):
        for x in range(width):
            if pixels[x, y][3] > 10:
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
    pad = 24
    crop = image.crop((
        max(0, min_x - pad),
        max(0, min_y - pad),
        min(width, max_x + pad + 1),
        min(height, max_y + pad + 1),
    ))
    dest.parent.mkdir(parents=True, exist_ok=True)
    crop.save(dest)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def serve(port: int) -> threading.Thread:
    handler = lambda *args, **kwargs: http.server.SimpleHTTPRequestHandler(  # noqa: E731
        *args, directory=str(ROOT), **kwargs
    )
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return thread


def render_frames(page, cut: str, frames: list[int], out_dir: Path, png: bool) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    total = len(frames)
    for index, frame in enumerate(frames):
        page.evaluate("(arg) => window.renderFrame(arg.n, arg.cut)", {"n": frame, "cut": cut})
        target = out_dir / f"frame-{frame:04d}.{'png' if png else 'jpg'}"
        page.screenshot(path=str(target), type="png" if png else "jpeg", quality=None if png else 92)
        if index % 48 == 0 or index == total - 1:
            print(f"  frame {frame} ({index + 1}/{total})", flush=True)


def encode(jpeg_dir: Path, out: Path, frames: int) -> None:
    import subprocess

    out.parent.mkdir(parents=True, exist_ok=True)
    pattern = str(jpeg_dir / "frame-%04d.jpg")
    # Frames are numbered by absolute index, which starts at 0 and is contiguous.
    command = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(FPS),
        "-start_number", "0",
        "-i", pattern,
        "-frames:v", str(frames),
        "-an",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-crf", "18", "-preset", "medium",
        "-g", "48", "-keyint_min", "24",
        "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(command, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the Rune pitch picture lock")
    parser.add_argument("--cut", choices=("90", "60"), default="90")
    parser.add_argument("--layout", choices=("wide", "square"), default="wide")
    parser.add_argument("--proof", action="store_true", help="Write a handful of PNG frames and stop")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    CACHE.mkdir(parents=True, exist_ok=True)
    knockout_logo(LOGO_SRC, CACHE / "rune-mark.png")
    port = free_port()
    serve(port)
    width, height = (1080, 1080) if args.layout == "square" else (1920, 1080)
    url = f"http://127.0.0.1:{port}/media-src/pitch-video/index.html"

    if args.proof:
        frames = [120, 500, 640, 820, 1400, 1860, 2000]
        if args.cut == "60":
            frames = [24, 120, 360, 640, 900, 1280]
        frames = [n for n in frames if n < CUT_FRAMES[args.cut]]
    else:
        frames = list(range(CUT_FRAMES[args.cut]))

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-dev-shm-usage", "--hide-scrollbars", "--force-device-scale-factor=1"],
        )
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(url, wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        if args.layout == "square":
            page.evaluate("() => document.body.classList.add('square')")
        else:
            page.evaluate("() => document.body.classList.add('wide')")
        if args.proof:
            render_frames(page, args.cut, frames, args.out, png=True)
        else:
            work = args.out.parent / f".frames-{args.cut}-{args.layout}"
            if work.exists():
                for old in work.glob("frame-*.jpg"):
                    old.unlink()
            render_frames(page, args.cut, frames, work, png=False)
            encode(work, args.out, CUT_FRAMES[args.cut])
            for old in work.glob("frame-*.jpg"):
                old.unlink()
            work.rmdir()
        print(f"wrote {args.out}", flush=True)
        # Chrome's pipe sometimes never answers close after a long screenshot run.
        os._exit(0)


if __name__ == "__main__":
    main()
