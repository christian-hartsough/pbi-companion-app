"""T-04, step 1: measure a bare pywebview window from source and as a packaged app. Pass/fail tests 3 and 4.

Order of work:
1. **Positive control (rule R-16).** A throwaway process listens on a port, and the port checker must see it.
   Otherwise a "no ports" result would mean nothing.
2. **From source:** step1_window.py with the inline page, the file:// page, and the file:// page with the model
   layer loading behind the window.
3. **Packaged:** a one-folder, windowed PyInstaller build, the way the app would ship. Its size, a cold run and a
   warm run, the file:// page, and the model layer. Unsigned for now (decision log row 34).
4. **Defender:** a report-only scan of the build, reusing the packaging check's scanner.

At every READY, the script lists the listening TCP ports and bound UDP sockets of the app's whole process tree,
including WebView2's own msedgewebview2 processes. Pass means no listening TCP port at all.
Results go to window-shell-step1.json, with no personal paths. Each run opens a small window for a few seconds.

Usage, from this folder (see README.md):
    .venv\\Scripts\\python measure_step1.py
"""

from __future__ import annotations

import getpass
import importlib.metadata as metadata
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import psutil

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent / "core"  # the Python core, which step 1 also packages
PACKAGING = HERE.parent / "packaging"
DIST, BUILD, REPORT = HERE / "dist", HERE / "build", HERE / "window-shell-step1.json"
APP = HERE / "step1_window.py"
NAME = "shell-step1"
WINDOWS = sys.platform == "win32"

sys.path.insert(0, str(PACKAGING))
from build_and_measure import COPY_METADATA, biggest_parts, defender_scan, folder_size  # noqa: E402

PRIVATE = sorted((s for s in {str(Path.home()), getpass.getuser(), platform.node()} if s and len(s) >= 3),
                 key=len, reverse=True)


def redact(text: str) -> str:
    for item in PRIVATE:
        text = re.sub(re.escape(item), "<hidden>", text, flags=re.IGNORECASE)
    return text


def ports_in_tree(pid: int) -> dict[str, Any]:
    """Listening TCP ports, bound UDP sockets and TCP connections of a process and all its children.

    A connection is listed by its far end only: the local address would name this PC on its network.
    """
    try:
        root = psutil.Process(pid)
        tree = [root] + root.children(recursive=True)
    except psutil.NoSuchProcess:
        return {"error": "the process had already exited"}
    names: dict[str, int] = {}
    tcp_listening, udp_bound, tcp_connected, denied = [], [], [], 0
    for proc in tree:
        try:
            name = proc.name()
            names[name] = names.get(name, 0) + 1
            for conn in proc.net_connections(kind="inet"):
                where = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "?"
                if conn.type == socket.SOCK_STREAM and conn.status == psutil.CONN_LISTEN:
                    tcp_listening.append({"process": name, "address": where})
                elif conn.type == socket.SOCK_DGRAM:
                    udp_bound.append({"process": name, "address": where})
                elif conn.type == socket.SOCK_STREAM and conn.raddr:
                    tcp_connected.append({"process": name, "remote": f"{conn.raddr.ip}:{conn.raddr.port}",
                                          "status": conn.status})
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            denied += 1
    return {"processes": names, "tcp_listening": tcp_listening, "udp_bound": udp_bound,
            "tcp_connected": tcp_connected, "access_denied": denied}


def positive_control() -> dict[str, Any]:
    """A process that listens and connects on purpose: the checker must report both, or its "none" means nothing."""
    code = ("import socket, time; s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(); "
            "c = socket.create_connection(s.getsockname()); a, _ = s.accept(); "
            "print('READY', flush=True); time.sleep(20)")
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    try:
        proc.stdout.readline()
        seen = ports_in_tree(proc.pid)
    finally:
        proc.kill()
    return {"checker_sees_a_known_listener": bool(seen.get("tcp_listening")),
            "checker_sees_a_known_connection": bool(seen.get("tcp_connected")),
            "access_denied": seen.get("access_denied")}


def run_window(command: list[str], timeout_s: float = 180) -> dict[str, Any]:
    """Start one window run, check its ports at READY, and collect its RESULT."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.jsonl"
        started = time.perf_counter()
        proc = subprocess.Popen([*command, "--report", str(report)], stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, text=True)
        watchdog = threading.Timer(timeout_s, proc.kill)
        watchdog.start()
        out: dict[str, Any] = {}
        try:
            while proc.poll() is None or report.exists():
                lines = report.read_text(encoding="utf-8").splitlines() if report.exists() else []
                if "launch_to_ready_s" not in out and any(line.startswith("READY ") for line in lines):
                    out["launch_to_ready_s"] = round(time.perf_counter() - started, 2)
                    out["ports"] = ports_in_tree(proc.pid)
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
        if "result" not in out:
            out["stderr_tail"] = [redact(line)[:200] for line in (proc.stderr.read() or "").splitlines()[-8:]]
        return out


def build_packaged() -> dict[str, Any]:
    """A one-folder, windowed (no console) PyInstaller build of the window app, with its page and the model layer."""
    BUILD.mkdir(exist_ok=True)
    folder = DIST / NAME
    if folder.exists():
        shutil.rmtree(folder)
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
               "--name", NAME, "--distpath", str(DIST), "--workpath", str(BUILD / NAME), "--specpath", str(BUILD),
               "--paths", str(CORE), "--add-data", f"{HERE / 'web'}{os.pathsep}web"]
    for package in COPY_METADATA["pydantic-ai"]:
        command += ["--copy-metadata", package]
    command.append(str(APP))
    log = BUILD / f"{NAME}.log"
    started = time.perf_counter()
    with log.open("w", encoding="utf-8") as handle:
        code = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT, cwd=HERE).returncode
    entry: dict[str, Any] = {"ok": code == 0, "build_s": round(time.perf_counter() - started, 1), "log": log.name}
    if code == 0:
        size, files = folder_size(folder)
        entry.update({"mb": round(size / 1e6, 1), "files": files, "biggest": biggest_parts(folder)})
    return entry


def exe() -> Path:
    return DIST / NAME / (f"{NAME}.exe" if WINDOWS else NAME)


def versions() -> dict[str, str]:
    found = {}
    for name in ["pywebview", "pythonnet", "psutil", "pyinstaller", "pydantic-ai-slim"]:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            found[name] = "not installed"
    return found


def passed(run: dict[str, Any]) -> bool:
    result = run.get("result", {})
    return bool(result) and "error" not in result and not run.get("ports", {}).get("tcp_listening")


def main() -> int:
    report: dict[str, Any] = {"platform": platform.platform(), "python": platform.python_version(), "versions": versions()}
    print("Checking that the port checker can see a listening port...")
    report["positive_control"] = positive_control()
    if not report["positive_control"]["checker_sees_a_known_listener"]:
        print("The port checker could not see a known listener, so its results would mean nothing. Stopping.")
        REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return 2

    runs: dict[str, Any] = {}
    source = [sys.executable, str(APP)]
    for label, extra in [("source, inline page", ["--page", "inline"]), ("source, file page", ["--page", "file"]),
                         ("source, file page + model layer", ["--page", "file", "--with-core"])]:
        print(f"Run: {label}...")
        runs[label] = run_window(source + extra)

    print("Building the packaged app (a few minutes)...")
    report["package"] = build_packaged()
    if report["package"]["ok"]:
        for label, extra in [("packaged, inline page (cold)", ["--page", "inline"]),
                             ("packaged, inline page (warm)", ["--page", "inline"]),
                             ("packaged, file page", ["--page", "file"]),
                             ("packaged, file page + model layer", ["--page", "file", "--with-core"])]:
            print(f"Run: {label}...")
            runs[label] = run_window([str(exe())] + extra)
        print("Asking Defender to scan the build...")
        report["defender"] = defender_scan(DIST / NAME)
        report["files_removed_after_running"] = report["package"]["files"] - folder_size(DIST / NAME)[1]
    report["runs"] = runs
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\nRun                                    Ready after   Listening TCP ports   Bridge p95 (idle / loading)")
    for label, run in runs.items():
        result = run.get("result", {})
        pings = (result.get("page_stats") or {}).get("pings", {})
        idle = pings.get("idle", {}).get("p95_ms", "-")
        loading = pings.get("core_loading", {}).get("p95_ms", "-")
        ports = run.get("ports", {}).get("tcp_listening")
        print(f"{label:38} {run.get('launch_to_ready_s', '-'):>8} s   {('none' if ports == [] else ports or '-')!s:>18}"
              f"   {idle} / {loading} ms" + ("" if passed(run) else "   FAILED"))
    for label, run in runs.items():
        if "core_import_s" in run.get("result", {}):
            print(f"Model layer load behind the window ({label}): {run['result']['core_import_s']} s")
    if report.get("package", {}).get("ok"):
        print(f"Packaged size: {report['package']['mb']} MB in {report['package']['files']} files; "
              f"Defender: {report['defender'].get('meaning', report['defender'].get('skipped'))}")
    elif "package" in report:
        print(f"The packaged build failed: see build/{report['package']['log']}")
    ok = all(passed(run) for run in runs.values()) and report.get("package", {}).get("ok", False)
    print(f"\n{'All runs passed.' if ok else 'Some runs did not pass.'} Saved {REPORT.name}.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
