"""The chat-library footprint gate (T-04 step 4, D-22): assistant-ui against CopilotKit, before either was built into
a real page. This is the evidence behind setting CopilotKit aside (decision log row 41).

For each candidate folder here (exact versions in its package.json, the rest pinned by its lock file):
1. Install it, with Scarf's install analytics switched off (SCARF_ANALYTICS=false; CopilotKit depends on Scarf).
2. Count the npm packages installed, and their size on disk.
3. Bundle a minimal chat (entry.jsx around stub-agent.js, a stand-in AG-UI agent with no server) into classic
   scripts with esbuild, as the real pages are, and measure the output.
4. Load it in headless Chromium under a page policy that blocks all network access (connect-src 'none'), send one
   message, and record whether the reply appeared, any request that left the page, and any policy violation.

The results are saved to gate-results.json. Run it from this folder in the cloud session (Linux), with the
Playwright of requirements-headless.txt:
    python check_gate.py
"""

from __future__ import annotations

import asyncio
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CANDIDATES = ("assistant-ui", "copilotkit")
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
          "img-src 'self' data:; connect-src 'none'; worker-src blob:; frame-src 'none'")
BUILD = """
import * as esbuild from "esbuild";
await esbuild.build({ entryPoints: ["entry.jsx"], bundle: true, minify: true, format: "iife", target: "es2022",
  jsx: "automatic", loader: { ".js": "jsx", ".woff2": "file", ".woff": "file", ".ttf": "file" },
  define: { "process.env.NODE_ENV": '"production"' }, outfile: "dist/app.js", logLevel: "warning",
  legalComments: "none" });
"""
WATCH = """window.__violations = []; document.addEventListener('securitypolicyviolation',
  e => window.__violations.push((e.effectiveDirective || e.violatedDirective) + ' ' + (e.blockedURI || '')));"""


def npm(*args: str, cwd: Path) -> None:
    command = ["npm.cmd" if os.name == "nt" else "npm", *args]
    env = {**os.environ, "SCARF_ANALYTICS": "false"}
    subprocess.run(command, cwd=cwd, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def installed_packages(node_modules: Path) -> int:
    """npm packages on disk, including nested ones: every folder that is a package's root."""
    count = 0
    for package_json in node_modules.rglob("package.json"):
        parent = package_json.parent
        if parent.parent.name == "node_modules" or (parent.parent.name.startswith("@")
                                                     and parent.parent.parent.name == "node_modules"):
            count += 1
    return count


def folder_bytes(folder: Path) -> int:
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def build(candidate: Path) -> dict[str, Any]:
    shutil.copy(HERE / "stub-agent.js", candidate / "stub-agent.js")
    if (candidate / "dist").exists():
        shutil.rmtree(candidate / "dist")
    subprocess.run(["node", "--input-type=module", "-e", BUILD], cwd=candidate, check=True)
    dist = candidate / "dist"
    others = [f for f in dist.iterdir() if f.name not in ("app.js", "app.css")]
    css = dist / "app.css"
    (candidate / "index.html").write_text(
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        f"<meta http-equiv=\"Content-Security-Policy\" content=\"{POLICY}\">"
        + ("<link rel=\"stylesheet\" href=\"dist/app.css\">" if css.exists() else "")
        + "<title>gate</title></head><body><div id=\"root\" style=\"height:600px\"></div>"
          "<script src=\"dist/app.js\"></script></body></html>", encoding="utf-8")
    return {"script_bytes": (dist / "app.js").stat().st_size, "style_bytes": css.stat().st_size if css.exists() else 0,
            "other_files": len(others), "other_bytes": sum(f.stat().st_size for f in others)}


async def run_page(candidate: Path) -> dict[str, Any]:
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 900, "height": 700})
        requests: list[str] = []
        errors: list[str] = []
        page.on("request", lambda r: requests.append(r.url))
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        await page.add_init_script(WATCH)
        await page.goto((candidate / "index.html").as_uri())
        await page.wait_for_timeout(2500)
        box = page.locator("textarea, input[type=text], [contenteditable=true]").first
        await box.click(timeout=5000)
        await box.type("Hello", delay=20)
        await page.keyboard.press("Enter")
        await page.wait_for_timeout(3000)
        text = await page.evaluate("document.getElementById('root').innerText")
        violations = await page.evaluate("window.__violations")
        await browser.close()
    outside = sorted({u for u in requests if not u.startswith(("file:", "data:", "blob:"))})
    counted: dict[str, int] = {}
    for violation in violations:
        counted[violation] = counted.get(violation, 0) + 1
    return {"reply_shown": "Contoso" in text, "requests_leaving_the_page": outside,
            "policy_violations": counted, "page_errors": errors[:5]}


def main() -> int:
    results: dict[str, Any] = {"date": datetime.date.today().isoformat(), "platform": platform.platform(),
                               "node": subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip(),
                               "policy": POLICY, "candidates": {}}
    for name in CANDIDATES:
        candidate = HERE / name
        print(f"{name}: installing...")
        npm("ci" if (candidate / "package-lock.json").exists() else "install", "--no-audit", "--no-fund", cwd=candidate)
        entry: dict[str, Any] = {"versions": json.loads((candidate / "package.json").read_text())["dependencies"],
                                 "packages_installed": installed_packages(candidate / "node_modules"),
                                 "installed_mb": round(folder_bytes(candidate / "node_modules") / 1e6, 1)}
        print(f"{name}: building and loading...")
        entry.update(build(candidate))
        entry.update(asyncio.run(run_page(candidate)))
        results["candidates"][name] = entry
    (HERE / "gate-results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for name, entry in results["candidates"].items():
        print(f"{name:13} {entry['packages_installed']:>4} packages, {entry['installed_mb']:>6} MB installed, "
              f"script {entry['script_bytes'] / 1e6:.2f} MB, {entry['other_files']} other files; "
              f"reply shown: {entry['reply_shown']}; requests: {len(entry['requests_leaving_the_page'])}; "
              f"violations: {entry['policy_violations']}")
    print("Saved gate-results.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
