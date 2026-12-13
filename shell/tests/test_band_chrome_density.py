"""Node offline checks for Rune band density helpers (B-14)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEST = REPO / "interface" / "workbench" / "tests" / "band-chrome-density.mjs"


def test_band_chrome_density_helpers():
    result = subprocess.run(
        ["node", str(TEST)],
        cwd=REPO / "interface",
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout + "\n" + result.stderr)
    assert result.returncode == 0, (
        "band chrome density node tests failed:\n" + result.stdout + result.stderr
    )
