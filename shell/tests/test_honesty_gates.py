"""Node offline checks for workbench Read only / History object-key honesty helpers."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEST = REPO / "interface" / "workbench" / "tests" / "honesty-gates.mjs"


def test_honesty_gates_permissions_and_history_keys():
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
        "honesty gates node tests failed:\n" + result.stdout + result.stderr
    )
