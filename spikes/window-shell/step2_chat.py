"""T-04, step 2: streaming chat through our checkpoint, in a pywebview window (decision log row 35).

measure_step2.py runs this from source. The window loads the chat page in web2/ through a file:// address, with no
web server. The conversation runs in chat_core.py: a stand-in for Claude streams a reply, proposes a change, and
our checkpoint pauses the run until you approve or decline it on the page's approval card.

How events reach the page (--bridge):
- push: a Python thread sends each batch of new events into the page with window.run_js.
- pull: the page asks for new events with a call that waits up to 250 ms for one to arrive.

The page can make only the calls in page_functions(). They are plain functions passed to window.expose(), with no
js_api object. pywebview finds the Python side of a page call by walking attributes from the js_api object, dot by
dot, with no check on the path (webview/util.py, js_bridge_call, version 6.2.1). An object that held the core would
let a page call reach the approval ledger. With exposed functions only, there is nothing to walk.

The page address carries no query string. pywebview hands it to WebView2 through .NET's Uri class, which treats '?'
in a file address as part of the file name, so the window showed ERR_FILE_NOT_FOUND (Windows, 2026-11-28; workboard
B-03). Python sends the page its settings with run_js once the page reports ready (configure in web2/chat.js).

The page's own measurements come back through finish(). This script adds the core's summary and writes JSON lines
to the --report file: READY, STREAMING (the first reply text has arrived), DONE (the conversation is over and
everything still runs, so the measuring script can check ports), then RESULT.

--page strict loads the same page with a Content-Security-Policy that allows only the page's own files. It shows
whether pywebview's bridge still works under one: its evaluate_js wraps scripts in eval().
"""

import time

T0 = time.perf_counter()  # as early as possible: everything after this counts toward startup

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any, Callable  # noqa: E402

import webview  # noqa: E402

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
HERE = Path(__file__).resolve().parent
WEB = HERE / "web2"

from chat_core import ChatCore, Outbox  # noqa: E402
from step1_window import Reporter  # noqa: E402


class Pusher(threading.Thread):
    """The push bridge: sends every new event to the page with run_js, in order, batching whatever piled up.

    run_js waits until the page has run the script, so a busy page gets bigger batches, not a backlog of calls.
    """

    def __init__(self, window: Any, outbox: Outbox, receiver: str = "window.chatTest.receive") -> None:
        super().__init__(name="push-bridge", daemon=True)
        self.window, self.outbox, self.receiver = window, outbox, receiver  # receiver: the page's function
        self.stop = threading.Event()
        self.calls, self.events, self.largest_batch = 0, 0, 0
        self.call_ms: list[float] = []
        self.error: str | None = None

    def run(self) -> None:
        cursor = 0
        while not self.stop.is_set():
            batch = self.outbox.after(cursor, wait_s=0.25)
            if not batch:
                continue
            started = time.perf_counter()
            try:
                # json.dumps escapes everything outside ASCII, so the text is a plain JavaScript literal.
                self.window.run_js(f"{self.receiver}({json.dumps(batch)})")
            except Exception as error:  # the window has closed
                self.error = f"{type(error).__name__}: {error}"[:200]
                return
            self.call_ms.append((time.perf_counter() - started) * 1000)
            cursor = batch[-1]["seq"]
            self.calls += 1
            self.events += len(batch)
            self.largest_batch = max(self.largest_batch, len(batch))

    def summary(self) -> dict[str, Any]:
        ordered = sorted(self.call_ms)
        pick = (lambda q: round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 1)) if ordered else None
        return {"calls": self.calls, "events": self.events, "largest_batch": self.largest_batch,
                "run_js_median_ms": pick(0.5) if pick else None, "run_js_p95_ms": pick(0.95) if pick else None,
                "error": self.error}


class App:
    """The window's state: the chat core, the bridge, and what the page has reported."""

    def __init__(self, bridge: str, log_path: Path, *, words: int, rate: float, reporter: Reporter,
                 markdown: bool = False) -> None:
        self.bridge = bridge
        self.core = ChatCore(log_path, words=words, rate=rate, markdown=markdown)
        self.reporter = reporter
        self.ready_event, self.finished = threading.Event(), threading.Event()
        self.ready_at: float | None = None
        self.page_info: dict[str, Any] = {}
        self.page_stats: dict[str, Any] | None = None
        self.marks: dict[str, float] = {}
        self.closed = False


def page_functions(app: App) -> list[Callable[..., Any]]:
    """The only calls the page can make. Plain functions for window.expose(): see the module docstring."""
    core = app.core

    def ready(info: dict[str, Any]) -> bool:
        app.page_info = info if isinstance(info, dict) else {}
        app.ready_at = time.perf_counter()
        app.ready_event.set()
        return True

    def ping() -> int:
        return 1

    def send(text: str) -> dict[str, Any]:
        return core.send(text)

    def respond(interrupt_id: str, approved: bool, digest: str | None, reason: str | None = None) -> dict[str, Any]:
        return core.respond(str(interrupt_id), approved, digest, reason)

    def poll(cursor: int) -> list[dict[str, Any]]:
        return core.outbox.after(int(cursor), wait_s=0.25) if app.bridge == "pull" else []

    def mark(name: str) -> bool:
        name = str(name)[:20]
        if name not in app.marks:  # each milestone once
            app.marks[name] = round(time.perf_counter() - T0, 2)
            app.reporter.emit(name.upper(), {"at_s": app.marks[name]})
        return True

    def finish(stats: dict[str, Any]) -> bool:
        app.page_stats = stats if isinstance(stats, dict) else {"unexpected": str(stats)[:200]}
        app.finished.set()
        return True

    return [ready, ping, send, respond, poll, mark, finish]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="T-04 step 2: streaming chat through our checkpoint.")
    parser.add_argument("--bridge", choices=["push", "pull"], default="push")
    parser.add_argument("--page", choices=["normal", "strict"], default="normal",
                        help="strict: the same page under a Content-Security-Policy")
    parser.add_argument("--auto", action="store_true", help="the page runs a two-turn conversation by itself")
    parser.add_argument("--words", type=int, default=400, help="words in each streamed reply")
    parser.add_argument("--rate", type=float, default=50.0, help="words a second")
    parser.add_argument("--timeout", type=float, default=120.0, help="seconds to wait for the page to finish")
    parser.add_argument("--end-hold", type=float, default=2.0, help="seconds to keep running after DONE")
    parser.add_argument("--report", type=Path, help="file to write READY, STREAMING, DONE and RESULT lines to")
    return parser.parse_args(argv)


def page_url(opts: argparse.Namespace) -> str:
    """The page's file:// address, with no query string or fragment: see the module docstring (B-03)."""
    return (WEB / ("strict.html" if opts.page == "strict" else "index.html")).as_uri()


def page_config(opts: argparse.Namespace) -> dict[str, Any]:
    """What the page needs to know, sent with run_js once it's ready: no eval, so a strict page policy can't block it."""
    return {"bridge": opts.bridge, "auto": opts.auto, "page": opts.page}


def drive(app: App, window: Any, opts: argparse.Namespace, result: dict[str, Any], shown: dict[str, float]) -> None:
    """The run itself, on its own thread once the window's event loop is up. `window` needs run_js, evaluate_js
    and destroy, so an offline check can pass a stand-in for pywebview's window."""
    pusher: Pusher | None = None
    try:
        if not app.ready_event.wait(60):
            result["error"] = "the page never reported ready"
            try:
                result["page_address_seen"] = window.get_current_url()  # where the window ended up instead
            except Exception as error:  # report it rather than crash the measurement
                result["page_address_error"] = str(error)[:200]
            return
        assert app.ready_at is not None
        result["shown_s"] = round(shown.get("at", app.ready_at) - T0, 2)
        result["ready_s"] = round(app.ready_at - T0, 2)
        result["page_info"] = app.page_info
        app.reporter.emit("READY", {"ready_s": result["ready_s"]})
        if opts.bridge == "push":
            pusher = Pusher(window, app.core.outbox)
            pusher.start()
        window.run_js(f"window.chatTest.configure({json.dumps(page_config(opts))})")  # the page starts from here
        if not app.finished.wait(opts.timeout):
            result["error"] = "the page never finished"
            try:
                app.page_stats = window.evaluate_js("window.chatTest.collectStats()")
            except Exception as error:  # report it rather than crash the measurement
                result["page_stats_error"] = str(error)[:200]
        if app.closed:
            result["closed_by_you"] = True
        else:
            app.reporter.emit("DONE", {})
            time.sleep(opts.end_hold)  # the measuring script checks ports while everything still runs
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


def new_app(opts: argparse.Namespace) -> App:
    log_dir = Path(tempfile.mkdtemp(prefix="shell-step2-"))  # the fake server's record of what it changed
    return App(opts.bridge, log_dir / "pbi-actions.jsonl", words=opts.words, rate=opts.rate,
               reporter=Reporter(opts.report))


def first_result(opts: argparse.Namespace) -> dict[str, Any]:
    return {"bridge": opts.bridge, "page": opts.page, "auto": opts.auto, "words": opts.words, "rate": opts.rate,
            "frozen": getattr(sys, "frozen", False)}


def main() -> int:
    opts = parse_args()
    app = new_app(opts)
    app.core.start()  # its own thread: the window opens while the MCP server starts
    size = (800, 620) if opts.auto else (980, 760)
    window = webview.create_window("Window shell spike, step 2", url=page_url(opts), width=size[0], height=size[1],
                                   text_select=True)
    window.expose(*page_functions(app))  # no js_api object: see the module docstring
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
