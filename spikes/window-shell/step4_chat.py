"""T-04, step 4: the chat building blocks, in a pywebview window (D-22).

measure_step4.py runs this from source. The window loads one of two chat pages from web4/ through a plain file://
address (B-03), both built by chat/build.mjs:
- --ui assistant-ui: assistant-ui with its AG-UI runtime. Our bridge agent turns its runs into calls to Python.
- --ui custom: a thin page of our own, grown from step 2's.
Behind both is step 2's chat core: a stand-in for Claude, here writing markdown with a heading, a list and a DAX
code block, then proposing a change that waits for your approval. Events reach the page by push (decision log
row 38); the page reaches Python only through plain exposed functions (row 36). --page strict adds the page
policy step 3 proved in WebView2, with no frames and no workers allowed.

Lines in the --report file: READY, STREAMING, DONE, RESULT, as in step 2.
"""

import time

T0 = time.perf_counter()  # as early as possible: everything after this counts toward startup

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import webview  # noqa: E402

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
HERE = Path(__file__).resolve().parent
WEB = HERE / "web4"

from step1_window import Reporter  # noqa: E402
from step2_chat import App, Pusher, page_functions  # noqa: E402

UIS = ("assistant-ui", "custom")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="T-04 step 4: the chat building blocks.")
    parser.add_argument("--ui", choices=UIS, default="custom")
    parser.add_argument("--page", choices=["normal", "strict"], default="normal")
    parser.add_argument("--auto", action="store_true", help="the page runs a two-turn conversation by itself")
    parser.add_argument("--words", type=int, default=400, help="words in each streamed reply")
    parser.add_argument("--rate", type=float, default=50.0, help="words a second")
    parser.add_argument("--timeout", type=float, default=150.0, help="seconds to wait for the page to finish")
    parser.add_argument("--end-hold", type=float, default=2.0, help="seconds to keep running after DONE")
    parser.add_argument("--report", type=Path, help="file to write READY, STREAMING, DONE and RESULT lines to")
    return parser.parse_args(argv)


def page_url(opts: argparse.Namespace) -> str:
    """A plain file:// address, with no query string (B-03)."""
    return (WEB / (f"{opts.ui}-strict.html" if opts.page == "strict" else f"{opts.ui}.html")).as_uri()


def page_config(opts: argparse.Namespace) -> dict[str, Any]:
    return {"auto": opts.auto, "page": opts.page}


def new_app(opts: argparse.Namespace) -> App:
    log_dir = Path(tempfile.mkdtemp(prefix="shell-step4-"))  # the fake server's record of what it changed
    return App("push", log_dir / "pbi-actions.jsonl", words=opts.words, rate=opts.rate,
               reporter=Reporter(opts.report), markdown=True)


def first_result(opts: argparse.Namespace) -> dict[str, Any]:
    return {"ui": opts.ui, "page": opts.page, "auto": opts.auto, "words": opts.words, "rate": opts.rate,
            "frozen": getattr(sys, "frozen", False)}


def drive(app: App, window: Any, opts: argparse.Namespace, result: dict[str, Any], shown: dict[str, float]) -> None:
    """The run, on its own thread once the window is up. `window` needs run_js, evaluate_js and destroy."""
    pusher: Pusher | None = None
    try:
        if not app.ready_event.wait(60):
            result["error"] = "the page never reported ready"
            try:
                result["page_address_seen"] = window.get_current_url()
            except Exception as error:
                result["page_address_error"] = str(error)[:200]
            return
        assert app.ready_at is not None
        result["shown_s"] = round(shown.get("at", app.ready_at) - T0, 2)
        result["ready_s"] = round(app.ready_at - T0, 2)
        result["page_info"] = app.page_info
        app.reporter.emit("READY", {"ready_s": result["ready_s"]})
        pusher = Pusher(window, app.core.outbox, receiver="window.chatBridge.receive")
        pusher.start()
        window.run_js(f"window.chatPage.configure({json.dumps(page_config(opts))})")
        if not app.finished.wait(opts.timeout):
            result["error"] = "the page never finished"
            try:
                app.page_stats = window.evaluate_js("window.chatPage.collectStats()")
            except Exception as error:
                result["page_stats_error"] = str(error)[:200]
        if app.closed:
            result["closed_by_you"] = True
        else:
            app.reporter.emit("DONE", {})
            time.sleep(opts.end_hold)
        result["page_stats"] = app.page_stats
        result["marks_s"] = app.marks
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"[:300]
    finally:
        if pusher is not None:
            pusher.stop.set()
            result["push"] = pusher.summary()
        app.core.close()
        result["core"] = app.core.summary()
        app.reporter.emit("RESULT", result)
        if not app.closed:
            window.destroy()


def main() -> int:
    opts = parse_args()
    if not (WEB / "dist" / f"{opts.ui}.js").exists():
        print("The chat pages aren't built yet: in the chat folder, run  npm ci  then  npm run build")
        return 2
    app = new_app(opts)
    app.core.start()  # its own thread: the window opens while the MCP server starts
    size = (900, 700) if opts.auto else (1000, 800)
    window = webview.create_window(f"Window shell spike, step 4: {opts.ui}", url=page_url(opts), width=size[0],
                                   height=size[1], text_select=True)
    window.expose(*page_functions(app))  # no js_api object (decision log row 36)
    shown: dict[str, float] = {}
    window.events.shown += lambda: shown.setdefault("at", time.perf_counter())

    def on_closed() -> None:
        app.closed = True
        app.finished.set()

    window.events.closed += on_closed
    result = first_result(opts)
    webview.start(func=lambda: drive(app, window, opts, result, shown), http_server=False, private_mode=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
