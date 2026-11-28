"""T-04, step 3: measure the Monaco DAX editor in a pywebview window, fed from your live model. Pass/fail test 2,
and test 3 again.

Before it starts:
- Monaco must be built: in the editor folder, `npm ci`, then `npm run build`.
- For your model (the default, --source real): Power BI Desktop open with the throwaway model, Microsoft's server
  installed as for T-15, and PBI_MODELING_MCP_ACCEPT_EULA=true in this terminal, only if you accept Microsoft's
  license. The server runs with --readonly, and the app makes metadata reads only.

Order of work:
1. **Positive control for the socket checker (rule R-16):** a deliberate listener and connection must be seen.
2. **Two automatic runs, about 40 seconds each:** the normal page and the strict page. Each page:
   - freezes itself once, and the meters must see it (rule R-16);
   - asks for suggestions in five contexts, five times each, on your model's names: tables, a table's columns,
     measures, functions, and the model's own functions;
   - does the same on a made-up model with 12,000 columns;
   - types DAX for about 10 seconds, with suggestions popping up, while frames are measured.
   The strict page also proves its policy is in force: its own eval() must be blocked.
3. **One hands-on run** (skip it with --no-hands-on): you write a few measures with autocomplete, then click Finish.
   --hands-on-only opens just this window again. It saves to window-shell-step3-hands-on.json, so the full
   run's report stays as it was.

Sockets are checked when the page is ready, when your model's names reach it, and at the end. Results go to
window-shell-step3.json: counts, timings and pass or fail only. No names from your model are saved.

Usage, from this folder (see README.md):
    .venv\\Scripts\\python measure_step3.py --file Throwaway
"""

from __future__ import annotations

import argparse
import json
import math
import os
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
APP = HERE / "step3_editor.py"
REPORT = HERE / "window-shell-step3.json"
EULA_URL = "https://go.microsoft.com/fwlink/?LinkId=2381247"  # as in T-15's probe_real_mcp.py

# Pass marks for test 2, set before the first run (rule R-14). Sources, read 2026-11-28:
# - web.dev, "Measure performance with the RAIL model" (https://web.dev/articles/rail): respond to input within
#   100 ms, so it feels instantaneous.
# - web.dev, "Interaction to Next Paint (INP)" (https://web.dev/articles/inp): 200 ms or less is good.
MARKS = {
    "suggest_p95_ms": 100,       # asking for suggestions to the list on screen, on your model and at 12,000 columns
    "frame_p95_ms": 33,          # while typing: 95% of frames within 33 ms, as in step 2
    "frame_slow_share": 0.01,    # while typing: at most 1% of frames over 50 ms
    "interaction_ms": 200,       # hands-on: every key press and click shows its result within this
    "control_seen_ms": 150,      # the meters must see at least this much of a deliberate freeze
}
READ_OPERATIONS = {"ListLocalInstances", "ListConnections", "List"}
CONTEXTS = {"tables", "a table's columns", "measures", "functions"}  # every one must run (B-05)
AUTOMATIC = [("automatic, normal page", []), ("automatic, strict page", ["--page", "strict"])]
HANDS_ON = ("hands-on, normal page", [])


def run_editor(args: list[str], timeout_s: float) -> dict[str, Any]:
    """Start one window run, check its sockets at READY, CATALOG and DONE, and collect its RESULT."""
    with tempfile.TemporaryDirectory() as tmp:
        report, errors = Path(tmp) / "report.jsonl", Path(tmp) / "stderr.txt"
        started = time.perf_counter()
        with errors.open("w", encoding="utf-8") as stderr:
            proc = subprocess.Popen([sys.executable, str(APP), *args, "--report", str(report)],
                                    stdout=subprocess.DEVNULL, stderr=stderr, text=True, cwd=HERE)
            watchdog = threading.Timer(timeout_s, proc.kill)
            watchdog.start()
            out: dict[str, Any] = {}
            try:
                while True:
                    text = report.read_text(encoding="utf-8") if report.exists() else ""
                    lines = text.split("\n")[:-1]  # complete lines only: the app may be mid-write
                    for kind in ("READY", "CATALOG", "DONE"):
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
        if "result" not in out or out["result"].get("error") or (out["result"].get("core") or {}).get("error"):
            out["stderr_tail"] = [redact(line)[:200] for line in errors.read_text(encoding="utf-8").splitlines()[-12:]]
        return out


def _get(data: Any, *path: str) -> Any:
    for key in path:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def verdicts(run: dict[str, Any], *, hands_on: bool = False) -> dict[str, bool]:
    """Each check for one run: True passes. Missing numbers fail, so a broken run can't pass by saying nothing."""
    result = run.get("result") or {}
    stats = result.get("page_stats") or {}
    core = result.get("core") or {}
    counts = stats.get("catalog_counts") or {}
    reads = core.get("app_reads") or []
    checks = {
        "ran_to_the_end": bool(stats) and "error" not in result and not core.get("error"),
        "no_listening_port": all(isinstance(run.get(key), dict) and "error" not in run[key]
                                 and not run[key].get("tcp_listening")
                                 for key in ("sockets_at_ready", "sockets_at_catalog", "sockets_at_done")),
        "meters_see_the_freeze": (_get(stats, "frames", "control", "max_ms") or 0) >= MARKS["control_seen_ms"],
        "editor_and_worker_run_from_file": (bool(_get(stats, "timings", "editor_created_ms"))
                                            and (stats.get("workers_made") or 0) >= 1 and stats.get("styled") is True),
        "connected_to_the_model": bool(_get(core, "desktop", "found")) and bool(_get(core, "desktop", "pinned")),
        "only_metadata_reads": bool(reads) and all(r.get("ok") and r.get("operation") in READ_OPERATIONS for r in reads),
        "names_reached_the_page": (counts.get("tables") or 0) > 0 and counts == (core.get("reads") or [{}])[-1].get("counts"),
    }
    if not hands_on:
        for group in ("live", "scale"):
            scenarios = _get(stats, "suggest", group) or {}
            checks[f"suggestions_complete_{group}"] = CONTEXTS <= set(scenarios) and all(
                s["shown"] == s["runs"] and s["kind_ok"] == s["runs"] and s["count_ok"] == s["runs"]
                for s in scenarios.values())
            checks[f"suggestions_fast_{group}"] = bool(scenarios) and all(
                (_get(s, "ms", "p95_ms") or math.inf) <= MARKS["suggest_p95_ms"] for s in scenarios.values())
        typing = _get(stats, "frames", "typing") or {}
        checks["typing_smooth"] = ((typing.get("p95_ms") or math.inf) <= MARKS["frame_p95_ms"]
                                   and typing.get("over_50_share", 1) <= MARKS["frame_slow_share"])
        page = result.get("page")
        checks["policy_control_as_expected"] = _get(stats, "policy", "eval_blocked") is (page == "strict")
    else:
        slow = {p: s for p, s in (stats.get("slow_interactions") or {}).items() if p != "control"}
        checks["meter_sees_a_slow_click"] = ((_get(stats, "slow_interactions", "control", "max_ms") or 0)
                                             >= MARKS["control_seen_ms"])
        checks["you_typed_in_the_editor"] = (_get(stats, "inputs", "by_phase", "editing") or 0) > 0
        checks["every_input_fast"] = all((s.get("max_ms") or 0) <= MARKS["interaction_ms"] for s in slow.values())
        refreshes = core.get("refreshes") or []
        first = ((core.get("reads") or [{}])[0].get("counts") or {}).get("measures")
        checks["refreshed_and_reconnected"] = bool(refreshes) and all(r.get("pinned_again") for r in refreshes)
        checks["refresh_saw_your_new_measure"] = first is not None and any(
            (r.get("after_reconnect") or {}).get("measures", 0) > first for r in refreshes)
    return checks


def worst_suggest(stats: dict[str, Any], group: str) -> Any:
    values = [_get(s, "ms", "p95_ms") for s in (_get(stats, "suggest", group) or {}).values()]
    values = [v for v in values if isinstance(v, (int, float))]
    return max(values) if values else "-"


def preflight(source: str) -> str | None:
    """Why the run can't start, or None."""
    if not (HERE / "web3" / "dist" / "editor.js").exists():
        return "Monaco isn't built yet. In the editor folder, run:  npm ci   then:  npm run build"
    if source == "real":
        if os.environ.get("PBI_MODELING_MCP_ACCEPT_EULA", "").lower() != "true":
            return (f"Read Microsoft's license for its server first: {EULA_URL}\n"
                    'If you accept it, run:  $env:PBI_MODELING_MCP_ACCEPT_EULA = "true"   then run this script again.')
        sys.path.insert(0, str(HERE.parent / "pydantic-ai-limits" / "windows"))
        try:
            from probe_real_mcp import find_server_binary
            find_server_binary()
        except Exception:
            return ("Microsoft's server isn't installed where T-15 put it. Install it as in "
                    "spikes/pydantic-ai-limits/README.md (Windows checks), then run this again.")
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="T-04 step 3: measure the Monaco DAX editor in a pywebview window.")
    parser.add_argument("--file", default="Throwaway", help="text in your Desktop model's entry, e.g. its file name")
    parser.add_argument("--port", type=int, help="your Desktop model's port, if it can't be found by name")
    parser.add_argument("--source", choices=["real", "fake"], default="real",
                        help="fake: a made-up model, with no Power BI needed (a dry run)")
    parser.add_argument("--no-hands-on", action="store_true", help="skip the run where you write measures")
    parser.add_argument("--hands-on-only", action="store_true",
                        help="only the run where you write measures; saves window-shell-step3-hands-on.json")
    opts = parser.parse_args()
    if opts.hands_on_only and opts.no_hands_on:
        parser.error("--hands-on-only and --no-hands-on can't be used together")
    report_path = REPORT.with_name("window-shell-step3-hands-on.json") if opts.hands_on_only else REPORT
    problem = preflight(opts.source)
    if problem:
        print(problem)
        return 2
    common = ["--source", opts.source, "--file", opts.file] + (["--port", str(opts.port)] if opts.port else [])
    report: dict[str, Any] = {"platform": platform.platform(), "python": platform.python_version(),
                              "versions": versions(), "marks": MARKS, "source": opts.source}
    print("Checking that the socket checker can see a listening port and a connection...")
    report["positive_control"] = control = positive_control()
    if not (control["checker_sees_a_known_listener"] and control["checker_sees_a_known_connection"]):
        print("The socket checker missed a known listener or connection, so its results would mean nothing. Stopping.")
        report_path.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
        return 2

    runs: dict[str, Any] = {}
    checks: dict[str, dict[str, bool]] = {}
    for label, extra in ([] if opts.hands_on_only else AUTOMATIC):
        print(f"Run: {label} (about 40 seconds; leave the window uncovered)...")
        runs[label] = run_editor(common + extra + ["--auto"], timeout_s=300)
        checks[label] = verdicts(runs[label])
        result = runs[label].get("result") or {}
        problem = (result.get("error") or (result.get("core") or {}).get("error")
                   or (None if result else "the window app stopped without a result"))
        if problem:
            print(f"  Stopped: {redact(str(problem))}")
            for line in runs[label].get("stderr_tail", [])[-2:]:
                print(f"  {line}")
            if result.get("page_address_seen"):
                print(f"  The window was at: {redact(result['page_address_seen'])}")
            report["runs"], report["checks"] = runs, checks
            report_path.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
            return 1
    if not opts.no_hands_on:
        label, extra = HANDS_ON
        print("\nHands-on run: a bigger window opens. Follow the steps at the top of the window:")
        print("  1. Click Check the meter once.")
        print("  2. Write two or three DAX measures with autocomplete: ' for tables, a table then [ for its")
        print("     columns, [ for measures, letters for functions.")
        print("  3. Add a new measure in Power BI Desktop, then click Refresh from model once.")
        print("  4. Click Finish. The window closes by itself.")
        runs[label] = run_editor(common + extra + ["--timeout", "900"], timeout_s=960)
        checks[label] = verdicts(runs[label], hands_on=True)

    report["runs"], report["checks"] = runs, checks
    report_path.write_text(redact(json.dumps(report, indent=2)), encoding="utf-8")
    print("\nRun                          Suggestions p95 (your model / 12,000 columns)   Typing frames p95")
    for label, run in runs.items():
        stats = _get(run, "result", "page_stats") or {}
        typing = _get(stats, "frames", "typing", "p95_ms") or "-"
        failed = [k for k, v in checks[label].items() if not v]
        print(f"{label:28} {worst_suggest(stats, 'live'):>8} / {worst_suggest(stats, 'scale'):<8} ms"
              f"{typing:>24} ms   {'pass' if not failed else 'FAIL: ' + ', '.join(failed)}")
    for label, run in runs.items():
        for entry in (_get(run, "result", "core", "refreshes") or []):
            print(f"Refresh ({label}): same connection {entry['same_connection']['measures']} measures, "
                  f"after reconnecting {entry['after_reconnect']['measures']} measures")
    ok = all(all(c.values()) for label, c in checks.items() if "strict" not in label)
    strict = checks.get("automatic, strict page")
    if strict:
        print(f"\nStrict page policy: {'everything works under it' if all(strict.values()) else 'see the failed checks'}"
              " (a finding, not test 2).")
    print(f"\n{'Test 2 and test 3 passed.' if ok else 'Some checks did not pass.'} Saved {report_path.name}.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
