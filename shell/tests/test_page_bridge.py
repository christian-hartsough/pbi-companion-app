"""What the product pages can reach in Python through pywebview's bridge (T-31 / row 36).

pywebview finds the Python side of a page call by walking attributes from the js_api object, dot by
dot, with no check on the path (webview/util.py, js_bridge_call, version 6.2.1). These tests run that
real dispatcher against a stand-in window, with no GUI.
"""

from __future__ import annotations

import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from webview.util import js_bridge_call

from shell.chat import ChatApp, build_session, page_config, page_functions, page_url, parse_args
from shell.demo import DemoSession
from shell.editor import EditorApp, page_config as editor_page_config
from shell.editor import page_functions as editor_page_functions
from shell.editor import page_url as editor_page_url
from shell.editor import parse_args as editor_parse_args
from shell.reporter import Reporter

WRITE = {"operation": "create", "name": "Probe"}

CHAT_EXPOSE = {
    "ready", "ping", "send", "respond", "undo", "history_load", "history_save",
    "canvas_load", "canvas_save", "image_generation_capabilities",
    "mark", "finish",
    "efficiency_dashboard", "session_usage_summary", "message_usage",
    "efficiency_settings", "record_tool_invocation",
    "model_health_dashboard", "model_health_export",
}


class StandInWindow(SimpleNamespace):
    def __init__(self, functions=None, js_api=None) -> None:
        super().__init__(_functions=functions or {}, _js_api=js_api, answers=[], answered=threading.Event())

    def evaluate_js(self, script: str) -> None:
        self.answers.append(script)
        self.answered.set()


def call(window: StandInWindow, name: str, *args, wait_s: float = 5.0) -> None:
    window.answered.clear()
    js_bridge_call(window, name, list(args), "value-1")
    window.answered.wait(wait_s)


@pytest.fixture
def app(tmp_path: Path):
    session = DemoSession(tmp_path / "log.jsonl", words=5, rate=1000, markdown=False,
                          data_root_path=tmp_path / "data", file_key="bridge")
    session.gov.ledger.request("call-1", "measure_operations", WRITE)
    return ChatApp(session, Reporter(None))


def test_shell_page_bridge_with_an_object_lets_a_crafted_call_reach_the_ledger(app):
    class ObjectApi:
        def __init__(self, held):
            self._app = held

        def ping(self):
            return 1

    window = StandInWindow(js_api=ObjectApi(app))
    call(window, "_app.session.gov.ledger.approve", "call-1")
    assert app.session.gov.ledger.approved.get("call-1")


def test_shell_chat_page_address_has_no_query_or_fragment():
    for page in ("normal", "strict"):
        opts = parse_args(["--demo", "--page", page, "--auto"])
        address = page_url(opts)
        assert address.startswith("file://") and "?" not in address and "#" not in address
        assert address.rsplit("/", 1)[-1] in ("index.html", "strict.html")
        assert page_config(opts) == {"auto": True, "page": page}


def test_shell_page_bridge_with_exposed_functions_reaches_nothing_else(app):
    functions = {f.__name__: f for f in page_functions(app)}
    assert set(functions) == CHAT_EXPOSE
    window = StandInWindow(functions=functions)
    for crafted in ("session.gov.ledger.approve", "_app.session.gov.ledger.approve", "send.__globals__.clear",
                    "respond.__closure__", "undo.__globals__.clear", "app.session.send", "app.session.undo"):
        call(window, crafted, "call-1", wait_s=0.5)
    assert window.answers == []
    assert app.session.gov.ledger.approved == {}
    call(window, "ping")
    assert window.answers and "value: '1'" in window.answers[-1]


def test_shell_undo_expose_refuses_unknown_change(app):
    """Exposed undo returns a plain refusal for an unknown change_id (started session; no app object)."""
    app.session.start(wait_s=60)
    try:
        functions = {f.__name__: f for f in page_functions(app)}
        result = functions["undo"]("no-such-change")
        assert isinstance(result, dict)
        assert result == {"ok": False, "reason": "change not found for this file"}
    finally:
        app.session.close()


def test_shell_build_session_wires_durable_data_root(tmp_path: Path):
    opts = parse_args(["--demo", "--data-root", str(tmp_path / "appdata"), "--file-key", "contoso-demo",
                       "--words", "5", "--rate", "1000"])
    session = build_session(opts)
    try:
        assert session.file_key == "contoso-demo"
        assert session.gov.snapshot_store is not None
        assert session.gov.audit.root == tmp_path / "appdata"
        assert session.mcp is not None
    finally:
        session.close()


def test_shell_history_load_save_round_trip(tmp_path: Path):
    opts = parse_args(["--demo", "--data-root", str(tmp_path / "appdata"), "--file-key", "contoso-demo",
                       "--words", "5", "--rate", "1000"])
    session = build_session(opts)
    app = ChatApp(session, Reporter(None))
    try:
        functions = {f.__name__: f for f in page_functions(app)}
        empty = functions["history_load"]("contoso-sales")
        assert empty["ok"] is True and empty["empty"] is True and empty["changes"] == []
        assert "history/contoso-sales/ledger.json" in empty["path"].replace("\\", "/")

        change = {
            "id": "chg-live-1",
            "objectKey": "measure:sales-amount",
            "title": "Sales Amount",
            "description": "Updated calculation logic",
            "kind": "measure",
            "source": "manual",
            "sourceLabel": "Manual",
            "status": "modified",
            "version": 1,
            "at": "2026-12-02T10:00:00-05:00",
            "author": "You",
            "changes": {"diff": "+ x", "properties": []},
            "impact": {"dependsOn": [], "affected": []},
            "validation": {"tests": "—", "standards": "—"},
            "detailsExtra": {},
        }
        saved = functions["history_save"]("contoso-sales", [change])
        assert saved["ok"] is True and saved["count"] == 1
        loaded = functions["history_load"]("contoso-sales")
        assert loaded["empty"] is False and loaded["changes"][0]["id"] == "chg-live-1"
        other = functions["history_load"]("other-file")
        assert other["empty"] is True
    finally:
        session.close()


def test_shell_canvas_load_save_round_trip(tmp_path: Path):
    from companion.governance.canvas_store import compile_prompt, default_design_spec

    opts = parse_args(["--demo", "--data-root", str(tmp_path / "appdata"), "--file-key", "contoso-demo",
                       "--words", "5", "--rate", "1000"])
    session = build_session(opts)
    app = ChatApp(session, Reporter(None))
    try:
        functions = {f.__name__: f for f in page_functions(app)}
        empty = functions["canvas_load"]("contoso-sales")
        assert empty["ok"] is True and empty["empty"] is True and empty["spec"] is None
        assert "canvas/contoso-sales/design.json" in empty["path"].replace("\\", "/")
        assert empty["image_generation"]["available"] is False

        caps = functions["image_generation_capabilities"]()
        reason = str(caps["reason"]).lower()
        assert caps["available"] is False
        assert "provider" in reason or "endpoint" in reason

        spec = default_design_spec()
        saved = functions["canvas_save"]("contoso-sales", {
            "spec": spec,
            "versions": [{
                "id": "v1",
                "status": "failed",
                "fingerprint": "abc",
                "prompt": compile_prompt(spec),
                "error": caps["reason"],
            }],
        })
        assert saved["ok"] is True
        loaded = functions["canvas_load"]("contoso-sales")
        assert loaded["empty"] is False and loaded["spec"]["design_id"] == "design-001"
        assert loaded["versions"][0]["id"] == "v1"
        other = functions["canvas_load"]("other-file")
        assert other["empty"] is True
    finally:
        session.close()


def test_shell_editor_page_address_has_no_query_or_fragment():
    for page in ("normal", "strict"):
        opts = editor_parse_args(["--page", page, "--auto"])
        address = editor_page_url(opts)
        assert address.startswith("file://") and "?" not in address and "#" not in address
        assert editor_page_config(opts) == {"auto": True, "page": page, "source": "fake"}


def test_shell_editor_page_functions_reach_nothing_else(tmp_path):
    with tempfile.TemporaryDirectory() as folder:
        opts = editor_parse_args(["--report", str(Path(folder) / "report.jsonl")])
        app = EditorApp(opts)
        functions = {f.__name__: f for f in editor_page_functions(app)}
        assert set(functions) == {"ready", "ping", "mark", "refresh", "finish"}
        window = StandInWindow(functions=functions)
        for crafted in ("core.reader.call", "app.core.refresh", "refresh.__globals__.clear", "finish.__closure__"):
            call(window, crafted, wait_s=0.5)
        assert window.answers == []
        call(window, "ping")
        assert window.answers and "value: '1'" in window.answers[-1]
