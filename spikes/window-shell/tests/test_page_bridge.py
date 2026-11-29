"""What the step 2 page can reach in Python through pywebview's bridge (T-04).

pywebview finds the Python side of a page call by walking attributes from the js_api object, dot by dot. It
checks nothing on the path (webview/util.py, js_bridge_call, version 6.2.1). These tests run that real dispatcher
against a stand-in window, with no GUI. An object that holds the core lets a crafted page call reach the approval
ledger: that's the positive control (rule R-16). Our window passes plain functions to expose() instead, and the
same crafted calls reach nothing.
"""

from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from webview.util import js_bridge_call

import step2_chat
import step3_editor
from step1_window import Reporter

WRITE = {"operation": "create", "name": "Probe"}


class StandInWindow(SimpleNamespace):
    """Just what js_bridge_call uses: the exposed functions, the js_api object, and evaluate_js for the answer."""

    def __init__(self, functions=None, js_api=None) -> None:
        super().__init__(_functions=functions or {}, _js_api=js_api, answers=[], answered=threading.Event())

    def evaluate_js(self, script: str) -> None:
        self.answers.append(script)
        self.answered.set()


def call(window: StandInWindow, name: str, *args, wait_s: float = 5.0) -> None:
    window.answered.clear()
    js_bridge_call(window, name, list(args), "value-1")
    window.answered.wait(wait_s)  # pywebview runs each call on its own thread, then answers with evaluate_js


@pytest.fixture
def app(tmp_path: Path):
    made = step2_chat.App("push", tmp_path / "log.jsonl", words=5, rate=1000, reporter=Reporter(None))
    made.core.gov.ledger.request("call-1", "measure_operations", WRITE)  # a change waiting for approval
    return made


def test_page_bridge_with_an_object_lets_a_crafted_call_reach_the_ledger(app):
    # The positive control: the usual pattern, a js_api object that holds the app.
    class ObjectApi:
        def __init__(self, held):
            self._app = held  # a leading underscore hides it from the page's list, but not from the dispatcher

        def ping(self):
            return 1

    window = StandInWindow(js_api=ObjectApi(app))
    call(window, "_app.core.gov.ledger.approve", "call-1")
    assert app.core.gov.ledger.approved.get("call-1")  # approved with no click


def test_page_address_has_no_query_or_fragment():
    # pywebview passes the address through .NET's Uri, which reads "?" and "#" in a file address as part of the file
    # name: the window showed ERR_FILE_NOT_FOUND on Windows (B-03). Linux can't reproduce that, so this pins the rule.
    for page in ("normal", "strict"):
        opts = step2_chat.parse_args(["--page", page, "--bridge", "pull", "--auto"])
        address = step2_chat.page_url(opts)
        assert address.startswith("file://") and "?" not in address and "#" not in address
        assert address.rsplit("/", 1)[-1] in ("index.html", "strict.html")
        assert step2_chat.page_config(opts) == {"bridge": "pull", "auto": True, "page": page}  # sent with run_js


def test_page_bridge_with_exposed_functions_reaches_nothing_else(app):
    functions = {f.__name__: f for f in step2_chat.page_functions(app)}
    window = StandInWindow(functions=functions)  # what step2_chat does: expose(), and no js_api object
    for crafted in ("core.gov.ledger.approve", "_app.core.gov.ledger.approve", "send.__globals__.clear",
                    "respond.__closure__", "app.core.send"):
        call(window, crafted, "call-1", wait_s=0.5)
    assert window.answers == []  # nothing ran, so nothing answered
    assert app.core.gov.ledger.approved == {}
    assert "App" in vars(step2_chat)  # the module's globals were not cleared through send.__globals__
    call(window, "ping")  # an exposed function still answers
    assert window.answers and "value: '1'" in window.answers[-1]


def test_editor_page_address_has_no_query_or_fragment():
    for page in ("normal", "strict"):
        opts = step3_editor.parse_args(["--page", page, "--auto"])
        address = step3_editor.page_url(opts)
        assert address.startswith("file://") and "?" not in address and "#" not in address  # B-03
        assert step3_editor.page_config(opts) == {"auto": True, "page": page, "source": "fake"}  # sent with run_js


def test_editor_page_functions_reach_nothing_else(tmp_path):
    app = step3_editor.App(step3_editor.parse_args(["--report", str(tmp_path / "report.jsonl")]))
    functions = {f.__name__: f for f in step3_editor.page_functions(app)}
    assert set(functions) == {"ready", "ping", "mark", "refresh", "finish"}
    window = StandInWindow(functions=functions)
    for crafted in ("core.reader.call", "app.core.refresh", "refresh.__globals__.clear", "finish.__closure__"):
        call(window, crafted, wait_s=0.5)
    assert window.answers == []  # nothing ran
    assert "App" in vars(step3_editor)
    call(window, "ping")  # positive control: an exposed function answers
    assert window.answers and "value: '1'" in window.answers[-1]


def test_chat_page_addresses_have_no_query_or_fragment():
    import step4_chat

    for ui in step4_chat.UIS:
        for page in ("normal", "strict"):
            opts = step4_chat.parse_args(["--ui", ui, "--page", page, "--auto"])
            address = step4_chat.page_url(opts)
            assert address.startswith("file://") and "?" not in address and "#" not in address  # B-03
            assert address.endswith(f"/{ui}-strict.html" if page == "strict" else f"/{ui}.html")
            assert step4_chat.page_config(opts) == {"auto": True, "page": page}  # sent with run_js
