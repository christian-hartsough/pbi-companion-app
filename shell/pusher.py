"""Push bridge: numbered AG-UI event batches into the page with run_js (decision log row 38).

Promoted from spikes/window-shell/step2_chat.Pusher. run_js waits until the page has run the script, so a busy
page gets bigger batches, not a backlog of calls.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Protocol


class OutboxLike(Protocol):
    def after(self, cursor: int, wait_s: float = 0.0) -> list[dict[str, Any]]: ...


class Pusher(threading.Thread):
    """Sends every new outbox event to the page with run_js, in order, batching whatever piled up."""

    def __init__(self, window: Any, outbox: OutboxLike, receiver: str = "window.chatBridge.receive") -> None:
        super().__init__(name="push-bridge", daemon=True)
        self.window, self.outbox, self.receiver = window, outbox, receiver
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
        return {
            "calls": self.calls,
            "events": self.events,
            "largest_batch": self.largest_batch,
            "run_js_median_ms": pick(0.5) if pick else None,
            "run_js_p95_ms": pick(0.95) if pick else None,
            "error": self.error,
        }
