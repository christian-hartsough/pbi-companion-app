"""Node offline checks for Canvas design-spec / prompt compiler (Phase 1)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEST = REPO / "interface" / "workbench" / "tests" / "canvas-design-spec.mjs"


def test_canvas_design_spec_and_prompt_determinism():
    result = subprocess.run(
        ["node", str(TEST)],
        cwd=REPO / "interface",
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout + "\n" + result.stderr)
    assert result.returncode == 0, "canvas design-spec node tests failed:\n" + result.stdout + result.stderr
