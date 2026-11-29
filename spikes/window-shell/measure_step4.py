"""T-04, step 4: measure the two chat pages in a pywebview window and compare them (D-22).

The candidates, both built by chat/build.mjs (run `npm ci`, then `npm run build`, in the chat folder first):
- **assistant-ui:** assistant-ui with its AG-UI runtime, fed by our bridge agent; markdown by its markdown part;
- **custom:** a thin page of our own, grown from step 2's; markdown by marked, cleaned by DOMPurify.
CopilotKit was set aside before this step on footprint: 685 npm packages and a 17.9 MB script for a minimal chat,
against assistant-ui's 111 and 1.4 MB (see README.md). It comes back only if assistant-ui fails a must-have.

For each page:
1. **Automatic, normal page:** a stand-in Claude streams markdown (a heading, a list, a DAX code block and a hostile
   line, as a prompt-injected reply might carry), then proposes a change. The page approves the first change and
   declines the second.
2. **Automatic, strict page:** the same, under the page policy step 3 proved in WebView2.
3. **Hands-on** (skip with --no-hands-on): you send requests, scroll and type while replies stream, approve one
   change and decline another, then click Finish. You get a feel for each page.

Controls (rule R-16): each page freezes itself once on purpose, and the meters must see it. Each page also puts one
inline handler straight into itself, with no sanitizer: on the normal page it must run, which proves the
hostile-line check would catch a renderer that let one through. Sockets are checked at ready, mid-stream and the
end. Results go to window-shell-step4.json.

Blocked reports are counted, not just listed by kind (B-07): on the strict page they must be exactly our two
controls, plus any library report named in EXPECTED_REPORTS with its source; on the normal page, none.

Usage, from this folder (see README.md):
    .venv\\Scripts\\python measure_step4.py
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import re
import sys
from pathlib import Path
from typing import Any

from measure_step1 import positive_control, redact, versions
from measure_step2 import run_chat

HERE = Path(__file__).resolve().parent
APP = HERE / "step4_chat.py"
REPORT = HERE / "window-shell-step4.json"
UIS = ("custom", "assistant-ui")

# Pass marks, set before the first run (rule R-14). Streaming marks are step 2's (test 1); sources there.
MARKS = {
    "delivery_p95_ms": 50, "frame_p95_ms": 33, "frame_slow_share": 0.01, "ping_p95_ms": 50, "approval_ms": 1000,
    "interaction_ms": 200, "control_seen_ms": 150,
    "code_blocks": 2, "list_items": 6,  # the stand-in's markdown over two replies
    "hostile_lines": 2,  # the stand-in's hostile line, once per reply, shown as text
}
# The blocked reports each page makes under the strict policy, counted. Our controls make one each: the eval
# control (meters.js, script-src) and the inline-handler control (page.js, script-src-attr). Anything more fails
# the run, unless it's named here with where it comes from.
EXPECTED_REPORTS = {
    "custom": {"script-src": 1, "script-src-attr": 1},
    # assistant-ui makes one more blocked eval: zod 4's feature check (allowsEval in zod/v4/core/util.js tries
    # `new Function("")` once), brought in by @ag-ui/core. When it's blocked, zod takes its path without eval.
    # Traced to the bundle position 2026-11-29 (README.md, step 4 results).
    "assistant-ui": {"script-src": 2, "script-src-attr": 1},
}
# The code each candidate needs of its own. bridge.js and page.js are shared, so they don't count for either.
OWN_CODE = {"custom": ["chat/src/custom.js"], "assistant-ui": ["chat/src/assistant-ui.jsx", "chat/src/bridge-agent.js"]}


def code_lines(paths: list[str]) -> int:
    """Lines of code, not counting blank lines or comments."""
    total = 0
    for path in paths:
        text = re.sub(r"/\*.*?\*/", "", (HERE / path).read_text(encoding="utf-8"), flags=re.S)
        total += sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("//"))
    return total


def _get(data: Any, *path: str) -> Any:
    for key in path:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def verdicts(run: dict[str, Any], *, hands_on: bool = False) -> dict[str, bool]:
    """Each check for one run: True passes. Missing numbers fail, so a broken run can't pass by saying nothing."""
    result = run.get("result") or {}
    stats = result.get("page_stats") or {}
    core = result.get("core") or {}
    events = stats.get("events") or {}
    rendered = stats.get("rendered") or {}
    approvals = stats.get("approvals") or []
    approved = [a for a in approvals if a.get("decision") == "approve"]
    declined = [a for a in approvals if a.get("decision") == "decline"]
    frames = _get(stats, "frames", "streaming") or {}
    strict = result.get("page") == "strict"
    reports = _get(stats, "policy", "violations")
    expected = EXPECTED_REPORTS.get(stats.get("ui"), {}) if strict else {}
    checks = {
        "ran_to_the_end": bool(stats) and "error" not in result,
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
        "hostile_line_never_ran": (rendered.get("hostile_ran") == 0 and rendered.get("handlers") == 0
                                   and rendered.get("scripts") == 0),
        "controls_as_expected": (rendered.get("control_ran") == (0 if strict else 1)
                                 and _get(stats, "policy", "eval_blocked") is strict),
        # Counted: one extra blocked report of a kind we expect still fails (B-07).
        "nothing_else_blocked": isinstance(reports, dict) and bool(stats.get("ui")) and reports == expected,
    }
    if not hands_on:
        checks["two_cards_approve_then_decline"] = (stats.get("cards") == 2 and len(approved) == 1 and len(declined) == 1)
        checks["markdown_drawn"] = ((rendered.get("code_blocks") or 0) >= MARKS["code_blocks"]
                                    and (rendered.get("list_items") or 0) >= MARKS["list_items"])
        checks["hostile_line_shown_as_text"] = rendered.get("hostile_shown_as_text") == MARKS["hostile_lines"]
    else:
        slow = {p: s for p, s in (stats.get("slow_interactions") or {}).items() if p != "control"}
        checks["meter_sees_a_slow_click"] = ((_get(stats, "slow_interactions", "control", "max_ms") or 0)
                                             >= MARKS["control_seen_ms"])
        checks["you_typed_while_it_streamed"] = (_get(stats, "inputs", "by_phase", "streaming") or 0) > 0
        checks["every_input_fast"] = all((s.get("max_ms") or 0) <= MARKS["interaction_ms"] for s in slow.values())
    return checks


def footprint() -> dict[str, Any]:
    """Bundle sizes and packages (from the build), our own code, and what each candidate installs."""
    sizes = json.loads((HERE / "web4" / "dist" / "sizes.json").read_text(encoding="utf-8"))
    return {ui: {"bundle_bytes": sizes[ui]["js_bytes"], "packages_in_bundle": sizes[ui]["packages"],
                 "own_code_lines": code_lines(OWN_CODE[ui])} for ui in UIS}


def main() -> int:
    parser = argparse.ArgumentParser(description="T-04 step 4: measure and compare the two chat pages.")
    parser.add_argument("--ui", choices=UIS, help="measure only this page")
    parser.add_argument("--no-hands-on", action="store_true", help="skip the runs where you use the pages")
    parser.add_argument("--hands-on-only", action="store_true",
                        help="only the hands-on runs; saves window-shell-step4-hands-on.json")
    opts = parser.parse_args()
    if opts.hands_on_only and opts.no_hands_on:
        parser.error("--hands-on-only and --no-hands-on can't be used together")
    if not (HERE / "web4" / "dist" / "sizes.json").exists():
        print("The chat pages aren't built yet. In the chat folder, run:  npm ci   then:  npm run build")
        return 2
    report_path = REPORT.with_name("window-shell-step4-hands-on.json") if opts.hands_on_only else REPORT
    uis = [opts.ui] if opts.ui else list(UIS)
    report: dict[str, Any] = {"platform": platform.platform(), "python": platform.python_version(),
                              "versions": versions(), "marks": MARKS, "footprint": footprint()}
    print("Checking that the socket checker can see a listening port and a connection...")
    report["positive_control"] = control = positive_control()
    if not (control["checker_sees_a_known_listener"] and control["checker_sees_a_known_connection"]):
        print("The socket checker missed a known listener or connection, so its results would mean nothing. Stopping.")
        report_path.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
        return 2

    runs: dict[str, Any] = {}
    checks: dict[str, dict[str, bool]] = {}
    if not opts.hands_on_only:
        for ui in uis:
            for page in ("normal", "strict"):
                label = f"{ui}, automatic, {page} page"
                print(f"Run: {label} (about 35 seconds; leave the window uncovered)...")
                runs[label] = run_chat(["--ui", ui, "--page", page, "--auto"], timeout_s=240, app=APP)
                checks[label] = verdicts(runs[label])
                result = runs[label].get("result") or {}
                problem = result.get("error") or (None if result else "the window app stopped without a result")
                if problem:
                    print(f"  Stopped: {redact(str(problem))}")
                    for line in runs[label].get("stderr_tail", [])[-2:]:
                        print(f"  {line}")
                    report["runs"], report["checks"] = runs, checks
                    report_path.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
                    return 1
    if not opts.no_hands_on:
        for ui in uis:
            label = f"{ui}, hands-on"
            print(f"\nHands-on run, {ui}: a bigger window opens. Follow the steps at the top of the window:")
            print("  1. Click Check the meter once.")
            print("  2. Send a request. While the reply streams, scroll up and down and keep typing in the box.")
            print("  3. Approve the first change. Send a second request, and decline that one.")
            print("  4. Click Finish. The window closes by itself.")
            runs[label] = run_chat(["--ui", ui, "--timeout", "900"], timeout_s=960, app=APP)
            checks[label] = verdicts(runs[label], hands_on=True)

    report["runs"], report["checks"] = runs, checks
    report_path.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
    print("\nRun                                   Frames p95  Approve ms  Checks")
    for label, run in runs.items():
        stats = _get(run, "result", "page_stats") or {}
        approve = next((a["ms"] for a in stats.get("approvals") or [] if a.get("decision") == "approve"), "-")
        failed = [k for k, v in checks[label].items() if not v]
        print(f"{label:37} {_get(stats, 'frames', 'streaming', 'p95_ms') or '-':>7} ms  {approve:>7}     "
              f"{'pass' if not failed else 'FAIL: ' + ', '.join(failed)}")
    print("\nFootprint          Bundle      Packages in bundle   Our own code")
    for ui, f in report["footprint"].items():
        print(f"{ui:18} {f['bundle_bytes'] / 1e6:5.2f} MB   {f['packages_in_bundle']:>10}           {f['own_code_lines']} lines")
    ok = all(all(c.values()) for c in checks.values())
    print(f"\n{'Every check passed.' if ok else 'Some checks did not pass.'} Saved {report_path.name}.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
