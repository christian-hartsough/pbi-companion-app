"""T-04, step 2: measure streaming chat through our checkpoint in a pywebview window. Pass/fail test 1, and test 3.

Order of work:
1. **Positive control for the socket checker (rule R-16).** A throwaway process listens on a port and connects to
   it, and the checker must see both. Otherwise "none" would mean nothing.
2. **Three automatic runs from source, about 30 seconds each.** Each page runs the same two-turn conversation by
   itself. A reply streams in, the approval card appears, and the page approves. A second reply streams in, and the
   page declines with a reason.
   - push bridge: Python sends each batch of events into the page with run_js;
   - pull bridge: the page asks for events with a call that waits for them;
   - push bridge, strict page: the same page under a Content-Security-Policy. This run is a finding, not part of
     test 1. pywebview's bridge wraps scripts in eval(), which such a policy can block.
3. **One hands-on run** (skip it with --no-hands-on). You scroll and type while a longer reply streams, then
   approve one change, decline another and click Finish.

Each page freezes itself once on purpose, and the meters must see it (rule R-16). At ready, mid-stream and at the
end, the script lists the listening ports, bound UDP sockets and TCP connections of the app's whole process tree,
including WebView2's msedgewebview2 processes. Results go to window-shell-step2.json, with no personal paths.

Usage, from this folder (see README.md):
    .venv\\Scripts\\python measure_step2.py
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from measure_step1 import ports_in_tree, positive_control, redact, versions

HERE = Path(__file__).resolve().parent
APP = HERE / "step2_chat.py"
REPORT = HERE / "window-shell-step2.json"

# Pass marks for test 1, set before the first run (rule R-14). Sources, read 2026-11-28:
# - web.dev, "Interaction to Next Paint (INP)" (https://web.dev/articles/inp): 200 ms or less is good.
# - Chrome for Developers, "Long Animation Frames API"
#   (https://developer.chrome.com/docs/web-platform/long-animation-frames): a frame over 50 ms is a long frame.
MARKS = {
    "delivery_p95_ms": 50,       # the core making an event to the page having it
    "frame_p95_ms": 33,          # while text streams, 95% of frames within 33 ms: at least 30 frames a second
    "frame_slow_share": 0.01,    # while text streams, at most 1% of frames over 50 ms (a stutter you can see)
    "ping_p95_ms": 50,           # while text streams, the page asking Python something
    "approval_ms": 1000,         # a click on Approve or Decline to the change's result arriving
    "interaction_ms": 200,       # hands-on: every key press and click shows its result within this (INP "good")
    "control_seen_ms": 150,      # the meters must see at least this much of the deliberate freeze
}
AUTOMATIC = [
    ("automatic, push bridge", ["--bridge", "push"]),
    ("automatic, pull bridge", ["--bridge", "pull"]),
    ("automatic, push bridge, strict page", ["--bridge", "push", "--page", "strict"]),
]
HANDS_ON = ("hands-on, push bridge", ["--bridge", "push", "--words", "1000"])


def run_chat(args: list[str], timeout_s: float, app: Path = APP) -> dict[str, Any]:
    """Start one window run, check its sockets at READY, STREAMING and DONE, and collect its RESULT."""
    with tempfile.TemporaryDirectory() as tmp:
        report, errors = Path(tmp) / "report.jsonl", Path(tmp) / "stderr.txt"
        started = time.perf_counter()
        with errors.open("w", encoding="utf-8") as stderr:
            proc = subprocess.Popen([sys.executable, str(app), *args, "--report", str(report)],
                                    stdout=subprocess.DEVNULL, stderr=stderr, text=True, cwd=HERE)
            watchdog = threading.Timer(timeout_s, proc.kill)
            watchdog.start()
            out: dict[str, Any] = {}
            try:
                while True:
                    text = report.read_text(encoding="utf-8") if report.exists() else ""
                    lines = text.split("\n")[:-1]  # complete lines only: the app may be mid-write
                    for kind in ("READY", "STREAMING", "DONE"):
                        key = f"sockets_at_{kind.lower()}"
                        if key not in out and any(line.startswith(kind + " ") for line in lines):
                            if kind == "READY":
                                out["launch_to_ready_s"] = round(time.perf_counter() - started, 2)
                            out[key] = ports_in_tree(proc.pid)
                    for line in lines:
                        if line.startswith("RESULT "):
                            out["result"] = json.loads(line[len("RESULT "):])
                    if "result" in out or proc.poll() is not None:
                        break
                    time.sleep(0.05)
                proc.wait(timeout=30)
            finally:
                watchdog.cancel()
        out["exit_code"] = proc.returncode
        if "result" not in out or out["result"].get("error"):
            out["stderr_tail"] = [redact(line)[:200] for line in errors.read_text(encoding="utf-8").splitlines()[-12:]]
        return out


def _get(data: dict[str, Any] | None, *path: str) -> Any:
    for key in path:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def verdicts(run: dict[str, Any], *, hands_on: bool = False) -> dict[str, bool]:
    """Each check for one run: True passes. Missing numbers fail, so a broken run can't pass by saying nothing."""
    result = run.get("result") or {}
    stats = result.get("page_stats") or {}
    core = result.get("core") or {}
    events = stats.get("events") or {}
    approvals = stats.get("approvals") or []
    approved = [a for a in approvals if a.get("decision") == "approve"]
    declined = [a for a in approvals if a.get("decision") == "decline"]
    frames = _get(stats, "frames", "streaming") or {}
    checks = {
        "ran_to_the_end": bool(result) and "error" not in result and bool(stats),
        "no_listening_port": all(isinstance(run.get(key), dict) and "error" not in run[key]
                                 and not run[key].get("tcp_listening")
                                 for key in ("sockets_at_ready", "sockets_at_streaming", "sockets_at_done")),
        "meters_see_the_freeze": (_get(stats, "frames", "control", "max_ms") or 0) >= MARKS["control_seen_ms"],
        "events_whole_and_in_order": (events.get("received") == core.get("events_made") and events.get("gaps") == 0
                                      and events.get("duplicates") == 0 and not events.get("errors")),
        "delivery_fast": (_get(stats, "delivery_ms", "p95_ms") or math.inf) <= MARKS["delivery_p95_ms"],
        "drawing_smooth": ((frames.get("p95_ms") or math.inf) <= MARKS["frame_p95_ms"]
                           and frames.get("over_50_share", 1) <= MARKS["frame_slow_share"]),
        "bridge_responsive": (_get(stats, "pings", "streaming", "p95_ms") or math.inf) <= MARKS["ping_p95_ms"],
        "one_write_per_approval": bool(approved) and len(core.get("writes") or []) == len(approved),
        "decline_writes_nothing_and_says_why": bool(declined) and stats.get("decline_reason_seen") is True,
        "answers_fast": bool(approvals) and all(a.get("ms", math.inf) <= MARKS["approval_ms"] for a in approvals),
    }
    if not hands_on:
        checks["two_cards_approve_then_decline"] = (stats.get("cards") == 2 and len(approved) == 1
                                                    and len(declined) == 1)
    else:
        slow = {phase: s for phase, s in (stats.get("slow_interactions") or {}).items() if phase != "control"}
        checks["meter_sees_a_slow_click"] = ((_get(stats, "slow_interactions", "control", "max_ms") or 0)
                                             >= MARKS["control_seen_ms"])
        checks["you_typed_while_it_streamed"] = (_get(stats, "inputs", "by_phase", "streaming") or 0) > 0
        checks["every_input_fast"] = all((s.get("max_ms") or 0) <= MARKS["interaction_ms"] for s in slow.values())
    return checks


def line(label: str, run: dict[str, Any], checks: dict[str, bool]) -> str:
    stats = _get(run, "result", "page_stats") or {}
    frames = _get(stats, "frames", "streaming") or {}
    return (f"{label:38} {_get(stats, 'delivery_ms', 'p95_ms') or '-':>6} ms  {frames.get('p95_ms', '-'):>6} ms  "
            f"{_get(stats, 'pings', 'streaming', 'p95_ms') or '-':>6} ms  "
            f"{'pass' if all(checks.values()) else 'FAIL: ' + ', '.join(k for k, v in checks.items() if not v)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="T-04 step 2: measure streaming chat in a pywebview window.")
    parser.add_argument("--no-hands-on", action="store_true", help="skip the run where you scroll and type")
    opts = parser.parse_args()
    report: dict[str, Any] = {"platform": platform.platform(), "python": platform.python_version(),
                              "versions": versions(), "marks": MARKS}
    print("Checking that the socket checker can see a listening port and a connection...")
    report["positive_control"] = control = positive_control()
    if not (control["checker_sees_a_known_listener"] and control["checker_sees_a_known_connection"]):
        print("The socket checker missed a known listener or connection, so its results would mean nothing. Stopping.")
        REPORT.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
        return 2

    runs: dict[str, Any] = {}
    checks: dict[str, dict[str, bool]] = {}
    for label, extra in AUTOMATIC:
        print(f"Run: {label} (about 30 seconds; leave the window uncovered)...")
        runs[label] = run_chat(extra + ["--auto"], timeout_s=240)
        checks[label] = verdicts(runs[label])
        result = runs[label].get("result") or {}
        if result.get("error") == "the page never reported ready":
            print(f"  The page never loaded. The window was at: {result.get('page_address_seen', 'unknown')}")
            print("  Stopping here: the other runs would fail the same way.")
            report["runs"], report["checks"] = runs, checks
            REPORT.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
            return 1
    if not opts.no_hands_on:
        label, extra = HANDS_ON
        print("\nHands-on run: a bigger window opens. Follow the steps at the top of the window:")
        print("  1. Click Check the meter once.")
        print("  2. Type any request and press Enter.")
        print("  3. While the reply streams, scroll up and down, and keep typing in the box.")
        print("  4. Approve the first change. Send a second request, and decline that one.")
        print("  5. Click Finish. The window closes by itself.")
        runs[label] = run_chat(extra + ["--timeout", "900"], timeout_s=960)
        checks[label] = verdicts(runs[label], hands_on=True)

    report["runs"], report["checks"] = runs, checks
    REPORT.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")

    print("\nRun                                    Delivery p95  Frames p95  Bridge p95  (while text streams)")
    for label, run in runs.items():
        print(line(label, run, checks[label]))
    test_runs = [label for label in checks if "strict" not in label]
    ok = all(all(checks[label].values()) for label in test_runs)
    strict = next((label for label in checks if "strict" in label), None)
    if strict:
        works = checks[strict]["events_whole_and_in_order"] and checks[strict]["one_write_per_approval"]
        print(f"\nStrict page policy: the bridge {'works' if works else 'does NOT work'} under it (a finding, not test 1).")
    print(f"\n{'Test 1 and test 3 passed.' if ok else 'Some checks did not pass.'} Saved {REPORT.name}.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
