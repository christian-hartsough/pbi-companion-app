"""Headless browser checks for the window-shell spike's steps 2, 3 and 4: the pre-flight before each Windows run.

**What it is.** Chromium is the open-source browser engine inside Chrome and Microsoft Edge, and WebView2, which
draws our app's window, is Edge's engine in an app. Headless means the browser runs with no window, driven by a
script (Playwright). The cloud session runs Linux, which has neither WebView2 nor a pywebview window. So each step's
real page, real Python core and real driver run here in headless Chromium, with a small stand-in for pywebview's
bridge: each page call runs on its own thread, answers come back as JSON, and run_js waits until the page has run
the script, as in pywebview 6.2.1. Each run is judged by the same checks as that step's measuring script.

**What it can't see:** WebView2 itself, pywebview's real bridge, .NET (where B-03 hid), Windows timers and a person's
input, and its socket checks see Linux processes, not the app's on Windows. So every pass or fail recorded in
README.md comes from the Windows runs. This check catches page and core bugs before you spend a run on them.

Usage, from this folder in the cloud session (Playwright from requirements-headless.txt):
    python headless_check.py            # steps 2, 3 and 4
    python headless_check.py --step 4   # one step
The results are saved to headless-check.json.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import os
import platform
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
sys.path.insert(0, str(HERE))

from measure_step1 import ports_in_tree  # noqa: E402

BRIDGE_JS = """
(() => {
  const names = %s;
  const api = {};
  names.forEach(name => {
    api[name] = (...args) => window.__py(name, JSON.stringify(args)).then(text => JSON.parse(text));
  });
  window.__violations = [];
  document.addEventListener('securitypolicyviolation',
    e => window.__violations.push((e.effectiveDirective || e.violatedDirective) + ' ' + (e.blockedURI || '')));
  window.addEventListener('DOMContentLoaded', () => setTimeout(() => {
    window.pywebview = { api: api };
    window.dispatchEvent(new CustomEvent('pywebviewready'));
  }, 30));
})();
"""


class StandInWindow:
    """What the drivers need from pywebview's window: run_js and evaluate_js that wait for the page, and destroy."""

    def __init__(self, page: Any, loop: asyncio.AbstractEventLoop) -> None:
        self.page, self.loop = page, loop

    def run_js(self, script: str) -> Any:
        return asyncio.run_coroutine_threadsafe(self.page.evaluate(script), self.loop).result(timeout=60)

    evaluate_js = run_js

    def destroy(self) -> None:
        pass

    def get_current_url(self) -> str:
        return self.page.url


def step_runs(step: int) -> list[tuple[str, list[str]]]:
    if step == 2:
        return [("push bridge", ["--bridge", "push"]), ("pull bridge", ["--bridge", "pull"]),
                ("push bridge, strict page", ["--bridge", "push", "--page", "strict"])]
    if step == 3:
        return [("normal page", ["--source", "fake"]), ("strict page", ["--source", "fake", "--page", "strict"])]
    return [(f"{ui}, {page} page", ["--ui", ui] + (["--page", "strict"] if page == "strict" else []))
            for ui in ("custom", "assistant-ui") for page in ("normal", "strict")]


def step_parts(step: int) -> tuple[Any, Callable[..., Any], Callable[..., None], Callable[..., Any]]:
    """The step's window module, how to make its app, how to drive it, and its measuring script's checks."""
    if step == 2:
        import measure_step2
        import step2_chat as module
        return module, module.new_app, lambda app, w, o, r, s: module.drive(app, w, o, r, s), measure_step2.verdicts
    if step == 3:
        import measure_step3
        import step3_editor as module
        return module, module.App, lambda app, w, o, r, s: module.drive(app, w, r, s), measure_step3.verdicts
    import measure_step4
    import step4_chat as module
    return module, module.new_app, lambda app, w, o, r, s: module.drive(app, w, o, r, s), measure_step4.verdicts


async def run_one(step: int, args: list[str]) -> dict[str, Any]:
    from playwright.async_api import async_playwright

    module, make_app, drive, verdicts = step_parts(step)
    report = Path(tempfile.mkdtemp(prefix="headless-")) / "report.jsonl"
    extra = ["--words", "150"] if step in (2, 4) else []
    opts = module.parse_args(args + ["--auto", "--end-hold", "0.3", "--report", str(report)] + extra)
    app = make_app(opts)
    app.core.start()
    functions = {f.__name__: f for f in module.page_functions(app)}

    async def call(name: str, args_json: str) -> str:  # each page call on its own thread, as in pywebview
        return json.dumps(await asyncio.to_thread(functions[name], *json.loads(args_json)))

    requests: list[str] = []
    errors: list[str] = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 960, "height": 700})
        page.on("request", lambda r: requests.append(r.url))
        page.on("pageerror", lambda e: errors.append(str(e)[:300]))
        page.on("console", lambda m: errors.append("console: " + m.text[:200]) if m.type == "error" else None)
        await page.expose_function("__py", call)
        await page.add_init_script(BRIDGE_JS % json.dumps(list(functions)))
        window = StandInWindow(page, asyncio.get_running_loop())
        result: dict[str, Any] = module.first_result(opts)
        driver = threading.Thread(target=drive, args=(app, window, opts, result, {}), daemon=True)
        driver.start()
        await page.goto(module.page_url(opts))
        while driver.is_alive():
            await asyncio.sleep(0.1)
        violations = await page.evaluate("window.__violations")
        browser_version = browser.version
        await browser.close()
    sockets = ports_in_tree(os.getpid())  # this Linux process tree: shape only, not the app on Windows
    run = {"result": result, "sockets_at_ready": sockets, "sockets_at_streaming": sockets,
           "sockets_at_catalog": sockets, "sockets_at_done": sockets}
    checks = verdicts(run)
    return {"checks": checks, "passed": all(checks.values()), "browser": browser_version,
            "requests_leaving_the_page": sorted({u for u in requests if not u.startswith(("file:", "data:", "blob:"))}),
            "policy_violations": sorted(set(violations)), "page_errors": errors[:5],
            "page_stats": result.get("page_stats"), "core": result.get("core"), "error": result.get("error")}


def main() -> int:
    parser = argparse.ArgumentParser(description="Headless browser checks for the window-shell steps 2 to 4.")
    parser.add_argument("--step", type=int, nargs="*", choices=[2, 3, 4], default=[2, 3, 4])
    opts = parser.parse_args()
    from importlib.metadata import version
    report: dict[str, Any] = {"date": datetime.date.today().isoformat(), "platform": platform.platform(),
                              "python": platform.python_version(), "playwright": version("playwright"), "runs": {}}
    for step in opts.step:
        for label, args in step_runs(step):
            name = f"step {step}, {label}"
            print(f"Run: {name}...")
            outcome = asyncio.run(run_one(step, args))
            report["runs"][name] = outcome
            failed = [k for k, v in outcome["checks"].items() if not v]
            print(f"  {'pass' if not failed else 'FAIL: ' + ', '.join(failed)}")
    report["browser"] = next(iter(report["runs"].values()))["browser"] if report["runs"] else None
    (HERE / "headless-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    ok = all(run["passed"] for run in report["runs"].values())
    print(f"\n{'Every run passed every check.' if ok else 'Some checks did not pass.'} Saved headless-check.json.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
