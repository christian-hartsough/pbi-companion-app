"""T-18: package both model-layer routes as Windows apps, measure them, and see how Windows Defender treats them.

For each route (Pydantic AI, and the official SDKs alone) it:
1. freezes the smoke app with PyInstaller into a one-folder build (dist/smoke-<route>/);
2. measures the folder: total size, file count, and the biggest packages inside it;
3. times a cold start and two warm starts (imports only), then runs the full smoke test. That's a governed
   turn against an in-process fake Claude server, plus, if Microsoft's server is installed and its license
   accepted, its tool list over stdio;
4. checks that real-time protection removed nothing, then asks Microsoft Defender to scan the folder
   (MpCmdRun, report only: -DisableRemediation). Some machines only allow this from an admin terminal.
It writes packaging-report.json (sizes, timings, results; no personal paths) and prints a summary.

Usage, from this folder (see README.md):
    .venv\\Scripts\\python build_and_measure.py              # build, measure, run and scan both routes
    .venv\\Scripts\\python build_and_measure.py --scan-only  # rescan existing builds, e.g. from an admin terminal
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LIMITS = HERE.parent / "pydantic-ai-limits"  # the Windows probes of Microsoft's server
CORE = HERE.parent.parent / "core"  # the Python core (promoted from the limit-test harness, T-12)
DIST, BUILD, REPORT = HERE / "dist", HERE / "build", HERE / "packaging-report.json"
VARIANTS = {"pydantic-ai": "smoke_pydantic_ai.py", "sdk-only": "smoke_sdk_only.py"}
WINDOWS = sys.platform == "win32"

# Packages that read their own installed metadata at import time need it copied into the build.
COPY_METADATA = {
    "pydantic-ai": ["pydantic-ai-slim", "pydantic-graph", "anthropic", "mcp", "fastmcp-slim", "genai-prices"],
    "sdk-only": ["anthropic", "mcp"],
}
VERSIONS_OF = ["pyinstaller", "pydantic-ai-slim", "anthropic", "mcp", "fastmcp-slim", "pydantic", "pydantic-core"]


def microsoft_server() -> Path | None:
    """Microsoft's server binary, if step 3 of the Windows checks installed it (never downloaded here)."""
    sys.path.insert(0, str(LIMITS / "windows"))
    try:
        from probe_real_mcp import find_server_binary
        return find_server_binary()
    except (ImportError, FileNotFoundError, SystemExit):
        return None


def folder_size(folder: Path) -> tuple[int, int]:
    files = [p for p in folder.rglob("*") if p.is_file()]
    return sum(p.stat().st_size for p in files), len(files)


def biggest_parts(folder: Path, top: int = 12) -> list[dict[str, Any]]:
    """The largest top-level entries inside the build's library folder, in MB."""
    inner = folder / "_internal" if (folder / "_internal").is_dir() else folder
    sizes: dict[str, int] = {}
    for p in inner.rglob("*"):
        if p.is_file():
            key = p.relative_to(inner).parts[0]
            sizes[key] = sizes.get(key, 0) + p.stat().st_size
    ranked = sorted(sizes.items(), key=lambda item: -item[1])[:top]
    return [{"part": name, "mb": round(size / 1e6, 1)} for name, size in ranked]


def build(variant: str, script: str) -> dict[str, Any]:
    BUILD.mkdir(exist_ok=True)
    log = BUILD / f"{variant}.log"
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--console",
               "--name", f"smoke-{variant}", "--distpath", str(DIST), "--workpath", str(BUILD / variant),
               "--specpath", str(BUILD / variant), "--paths", str(CORE)]
    for package in COPY_METADATA[variant]:
        command += ["--copy-metadata", package]
    command.append(str(HERE / script))
    started = time.perf_counter()
    with log.open("w", encoding="utf-8") as out:
        code = subprocess.run(command, stdout=out, stderr=subprocess.STDOUT, cwd=HERE).returncode
    return {"ok": code == 0, "seconds": round(time.perf_counter() - started, 1), "log": log.name}


def executable(variant: str) -> Path:
    return DIST / f"smoke-{variant}" / (f"smoke-{variant}.exe" if WINDOWS else f"smoke-{variant}")


def timed_run(args: list[str], env: dict[str, str] | None = None) -> tuple[float, int, str]:
    started = time.perf_counter()
    done = subprocess.run(args, capture_output=True, text=True, env=env, timeout=300)
    return time.perf_counter() - started, done.returncode, (done.stdout.strip().splitlines() or [""])[-1]


def run_smoke(variant: str, server: Path | None) -> dict[str, Any]:
    exe = executable(variant)
    starts = [timed_run([str(exe), "--startup-only"])[0] for _ in range(3)]  # the first one is the cold start
    args = [str(exe)] + (["--mcp-server", str(server)] if server else [])
    seconds, code, last = timed_run(args)
    try:
        result = json.loads(last)
    except ValueError:
        result = {"ok": False, "unparsed_output": last[:300]}
    return {"cold_start_s": round(starts[0], 2), "warm_start_s": round(statistics.median(starts[1:]), 2),
            "full_run_s": round(seconds, 2), "exit_code": code, "result": result,
            "mcp_checked": server is not None and os.environ.get("PBI_MODELING_MCP_ACCEPT_EULA", "").lower() == "true"}


def defender_scan(folder: Path) -> dict[str, Any]:
    """Ask Microsoft Defender to scan the folder, report only. Exit code 0 means no threats, 2 means threats."""
    if not WINDOWS:
        return {"skipped": "not Windows"}
    candidates = [Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Windows Defender" / "MpCmdRun.exe"]
    platform_dir = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft" / "Windows Defender" / "Platform"
    if platform_dir.is_dir():
        candidates += sorted(platform_dir.glob("*/MpCmdRun.exe"), reverse=True)
    tool = next((c for c in candidates if c.exists()), None)
    if tool is None:
        return {"skipped": "MpCmdRun.exe not found (another antivirus product may be in charge)"}
    started = time.perf_counter()
    done = subprocess.run([str(tool), "-Scan", "-ScanType", "3", "-File", str(folder), "-DisableRemediation"],
                          capture_output=True, text=True, timeout=1800)
    lines = [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    meaning = {0: "no threats found", 2: "THREATS FOUND"}.get(done.returncode, "the scan did not complete (try an admin terminal)")
    return {"exit_code": done.returncode, "meaning": meaning, "seconds": round(time.perf_counter() - started, 1),
            "last_lines": [line[:160] for line in lines[-4:]]}


def versions() -> dict[str, str]:
    found = {}
    for name in VERSIONS_OF:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            found[name] = "not installed"
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="T-18: build, measure, run and scan both routes.")
    parser.add_argument("--scan-only", action="store_true", help="only rescan existing builds with Defender")
    parser.add_argument("--variant", choices=sorted(VARIANTS), help="build just one route")
    opts = parser.parse_args()
    chosen = {opts.variant: VARIANTS[opts.variant]} if opts.variant else VARIANTS

    report: dict[str, Any] = json.loads(REPORT.read_text(encoding="utf-8")) if opts.scan_only and REPORT.exists() else {}
    report.update({"platform": platform.platform(), "python": platform.python_version(), "versions": versions()})
    server = microsoft_server()
    if server is not None:
        size, files = folder_size(server.parent)
        report["microsoft_server"] = {"mb": round(size / 1e6, 1), "files": files}
    routes = report.setdefault("routes", {})
    for variant, script in chosen.items():
        folder = DIST / f"smoke-{variant}"
        entry = routes.setdefault(variant, {})
        if not opts.scan_only:
            print(f"Building {variant} (this takes a few minutes)...")
            if folder.exists():
                shutil.rmtree(folder)
            entry.clear()
            entry["build"] = build(variant, script)
            if not entry["build"]["ok"]:
                print(f"  The build failed: see build/{entry['build']['log']}")
                continue
            size, files = folder_size(folder)
            entry.update({"mb": round(size / 1e6, 1), "files": files, "biggest": biggest_parts(folder)})
            print(f"  Built: {entry['mb']} MB in {files} files. Running it...")
            entry["smoke"] = run_smoke(variant, server)
            entry["files_removed_after_running"] = files - folder_size(folder)[1]  # real-time protection at work?
        if folder.exists():
            print(f"  Asking Defender to scan {variant}...")
            entry["defender"] = defender_scan(folder)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\nRoute         Size    Files  Cold start  Warm start  Smoke test   Defender")
    for variant, entry in routes.items():
        smoke = entry.get("smoke", {})
        passed = smoke.get("result", {}).get("ok")
        print(f"{variant:12} {entry.get('mb', '-'):>6} MB {entry.get('files', '-'):>6}  {smoke.get('cold_start_s', '-'):>8} s"
              f"  {smoke.get('warm_start_s', '-'):>8} s  {'passed' if passed else 'FAILED':>10}"
              f"   {entry.get('defender', {}).get('meaning', entry.get('defender', {}).get('skipped', '-'))}")
    if "microsoft_server" in report:
        print(f"Microsoft's server (bundled separately): {report['microsoft_server']['mb']} MB")
    removed = [v for v, e in routes.items() if e.get("files_removed_after_running")]
    if removed:
        print(f"Files disappeared after running {', '.join(removed)}: real-time protection may have removed them.")
    print(f"\nSaved {REPORT.name}.")
    return 0 if all(e.get("smoke", {}).get("result", {}).get("ok") for e in routes.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
