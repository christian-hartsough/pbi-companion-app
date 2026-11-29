"""Pusher batches numbered outbox events into run_js, in order (decision log row 38)."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

from companion.session import Outbox
from shell.pusher import Pusher


class RecordingWindow(SimpleNamespace):
    def __init__(self) -> None:
        super().__init__(scripts=[], lock=threading.Lock())

    def run_js(self, script: str) -> None:
        with self.lock:
            self.scripts.append(script)


def test_pusher_delivers_numbered_batches_in_order():
    outbox = Outbox()
    window = RecordingWindow()
    pusher = Pusher(window, outbox, receiver="window.chatBridge.receive")
    pusher.start()
    try:
        for i in range(1, 4):
            outbox.put({"type": "TEXT_MESSAGE_CONTENT", "delta": f"w{i}", "timestamp": i})
        deadline = time.time() + 5
        while time.time() < deadline:
            with window.lock:
                if window.scripts:
                    break
            time.sleep(0.02)
        with window.lock:
            assert window.scripts, "pusher never called run_js"
            joined = "\n".join(window.scripts)
        assert "window.chatBridge.receive(" in joined
        assert '"seq": 1' in joined and '"seq": 2' in joined and '"seq": 3' in joined
        summary = pusher.summary()
        assert summary["events"] >= 3
        assert summary["calls"] >= 1
        assert summary["error"] is None
    finally:
        pusher.stop.set()
        pusher.join(2)


def test_pusher_stops_cleanly_when_run_js_fails():
    outbox = Outbox()

    class BrokenWindow:
        def run_js(self, script: str) -> None:
            raise RuntimeError("window closed")

    pusher = Pusher(BrokenWindow(), outbox)
    pusher.start()
    outbox.put({"type": "RUN_STARTED", "timestamp": 1})
    pusher.join(5)
    assert pusher.error and "RuntimeError" in pusher.error
