"""History ledger file-switch races (load generation + debounced persist key)."""

from __future__ import annotations

import subprocess

from shell.paths import REPO

RACE_TEST = REPO / "interface" / "workbench" / "tests" / "history-ledger-races.mjs"


def test_history_ledger_stale_load_and_persist_key_races():
    """Node race harness: stale loadHistoryForFile discarded; debounce flushes prior file_key."""
    assert RACE_TEST.is_file()
    result = subprocess.run(
        ["node", "--test", str(RACE_TEST)],
        cwd=str(REPO / "interface"),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            "history-ledger race tests failed:\n"
            + (result.stdout or "")
            + (result.stderr or "")
        )
