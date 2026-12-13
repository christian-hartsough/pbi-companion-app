#!/usr/bin/env python3
"""Captions VTT from beat table (short labels, not full VO)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BEATS = ROOT / "remotion" / "beats.ts"
OUT_MAIN = ROOT / "out" / "product-demo-v3.vtt"
STORE_HINT = "captions match beat.caption, shorter than VO"


def ts(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def parse_beats() -> list[tuple[float, float, str]]:
    text = (ROOT / "remotion" / "beats.ts").read_text(encoding="utf-8")
    blocks = re.findall(
        r"id:\s*\"(\w+)\"[\s\S]*?startSec:\s*([0-9.]+)[\s\S]*?durationSec:\s*([0-9.]+)[\s\S]*?caption:\s*\"([^\"]+)\"",
        text,
    )
    rows = []
    for _id, start, dur, cap in blocks:
        s = float(start)
        d = float(dur)
        rows.append((s, s + d, cap))
    return rows


def main() -> None:
    rows = parse_beats()
    lines = ["WEBVTT", ""]
    for i, (a, b, cap) in enumerate(rows, 1):
        lines += [str(i), f"{ts(a)} --> {ts(b)}", cap, ""]
    out = ROOT / "out" / "rune-fun-main-v3.vtt"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out, "cues", len(rows))


if __name__ == "__main__":
    main()
