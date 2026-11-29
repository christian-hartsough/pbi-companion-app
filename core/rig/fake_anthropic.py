"""A scripted stand-in for the Anthropic Messages API, for offline limit tests.

It speaks just enough of the wire format (JSON responses and server-sent events)
for the official Anthropic SDK to parse it, and it records every request it
receives. Tests use the record to check exactly what left the app: which path,
which model, how many attempts, which settings, and whether any data crossed the
egress boundary.

Each incoming request consumes the next scripted `Turn`. A turn can be a normal
model response, an HTTP error, a stall, a cut-off tool call, or a dropped
connection.
"""

from __future__ import annotations

import itertools
import json
import socket
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

# Error "type" values the Anthropic API uses, by HTTP status.
_ERROR_TYPES = {
    400: "invalid_request_error",
    401: "authentication_error",
    402: "billing_error",
    403: "permission_error",
    404: "not_found_error",
    413: "request_too_large",
    429: "rate_limit_error",
    500: "api_error",
    529: "overloaded_error",
}


@dataclass
class Turn:
    """One scripted response (or failure) for one HTTP request."""

    blocks: list[dict[str, Any]] = field(default_factory=list)
    stop_reason: str = "end_turn"
    stop_details: dict[str, Any] | None = None
    usage: dict[str, int] = field(default_factory=lambda: {"input_tokens": 12, "output_tokens": 7})
    # Failure behaviors.
    status: int = 200                       # non-200 sends an Anthropic-style error body
    error_type: str | None = None           # overrides the error type the status implies
    error_message: str | None = None        # overrides "scripted <status>", e.g. the real out-of-credit text
    error_details: dict[str, Any] | None = None  # the error's "details", e.g. {"error_code": ...}
    headers: dict[str, str] = field(default_factory=dict)  # e.g. retry-after-ms for 429s
    stall_before_s: float = 0.0             # wait before sending anything (timeouts)
    stall_after_event: int | None = None    # pause after this SSE event index (cancellation)
    stall_s: float = 0.0
    drop_after_event: int | None = None     # cut the connection after this SSE event index
    delay_between_events_s: float = 0.0     # pacing, to prove events stream incrementally


def text(value: str) -> dict[str, Any]:
    """A text content block."""
    return {"type": "text", "text": value}


def tool_use(call_id: str, name: str, args: dict[str, Any] | None = None, *, raw_json: str | None = None) -> dict[str, Any]:
    """A tool_use block. `raw_json` sends the input exactly as given (for truncated or malformed input)."""
    block: dict[str, Any] = {"type": "tool_use", "id": call_id, "name": name, "input": args or {}}
    if raw_json is not None:
        block["raw_json"] = raw_json
    return block


@dataclass
class Recorded:
    """One request the fake server received."""

    path: str
    headers: dict[str, str]
    raw: bytes
    body: dict[str, Any]
    at: float


def _chunks(value: str, size: int) -> list[str]:
    return [value[i : i + size] for i in range(0, len(value), size)] or [""]


class FakeAnthropic:
    """Run with `with FakeAnthropic() as api:`; point a client at `api.base_url`."""

    def __init__(self, *turns: Turn) -> None:
        self.requests: list[Recorded] = []
        self._turns: list[Turn] = list(turns)
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler_class())
        self._httpd.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self._httpd.server_address[1]}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    # --- lifecycle -----------------------------------------------------------

    def __enter__(self) -> FakeAnthropic:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()

    # --- scripting and inspection ---------------------------------------------

    def script(self, *turns: Turn) -> None:
        """Queue more scripted responses."""
        with self._lock:
            self._turns.extend(turns)

    @property
    def message_requests(self) -> list[Recorded]:
        """Requests that asked for a model response (excludes token counting)."""
        return [r for r in self.requests if not r.path.rstrip("/").endswith("count_tokens")]

    def all_request_text(self) -> str:
        """Every request body as one string, for canary searches."""
        return "\n".join(r.raw.decode("utf-8", "replace") for r in self.requests)

    def _next_turn(self) -> Turn:
        with self._lock:
            if self._turns:
                return self._turns.pop(0)
        return Turn(blocks=[text("(no scripted turn left)")])

    # --- wire format -----------------------------------------------------------

    def _message_json(self, turn: Turn, model: str) -> dict[str, Any]:
        content = []
        for block in turn.blocks:
            if block["type"] == "tool_use":
                content.append({"type": "tool_use", "id": block["id"], "name": block["name"], "input": block["input"]})
            else:
                content.append(block)
        message: dict[str, Any] = {
            "id": f"msg_fake_{next(self._ids)}",
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": content,
            "stop_reason": turn.stop_reason,
            "stop_sequence": None,
            "usage": dict(turn.usage),
        }
        if turn.stop_details:
            message["stop_details"] = turn.stop_details
        return message

    def _sse_events(self, turn: Turn, model: str) -> list[tuple[str, dict[str, Any]]]:
        usage = turn.usage
        start_usage = {
            "input_tokens": usage.get("input_tokens", 0),
            "output_tokens": 1,
            "cache_read_input_tokens": usage.get("cache_read_input_tokens", 0),
            "cache_creation_input_tokens": usage.get("cache_creation_input_tokens", 0),
        }
        events: list[tuple[str, dict[str, Any]]] = [
            ("message_start", {"type": "message_start", "message": {
                "id": f"msg_fake_{next(self._ids)}", "type": "message", "role": "assistant", "model": model,
                "content": [], "stop_reason": None, "stop_sequence": None, "usage": start_usage}}),
        ]
        for index, block in enumerate(turn.blocks):
            if block["type"] == "text":
                events.append(("content_block_start", {"type": "content_block_start", "index": index,
                                                       "content_block": {"type": "text", "text": ""}}))
                for piece in _chunks(block["text"], 12):
                    events.append(("content_block_delta", {"type": "content_block_delta", "index": index,
                                                           "delta": {"type": "text_delta", "text": piece}}))
            elif block["type"] == "tool_use":
                events.append(("content_block_start", {"type": "content_block_start", "index": index,
                                                       "content_block": {"type": "tool_use", "id": block["id"],
                                                                         "name": block["name"], "input": {}}}))
                raw = block.get("raw_json", json.dumps(block["input"]))
                for piece in _chunks(raw, 16):
                    events.append(("content_block_delta", {"type": "content_block_delta", "index": index,
                                                           "delta": {"type": "input_json_delta", "partial_json": piece}}))
            events.append(("content_block_stop", {"type": "content_block_stop", "index": index}))
        delta: dict[str, Any] = {"stop_reason": turn.stop_reason, "stop_sequence": None}
        if turn.stop_details:
            delta["stop_details"] = turn.stop_details
        events.append(("message_delta", {"type": "message_delta", "delta": delta,
                                         "usage": {"output_tokens": usage.get("output_tokens", 0)}}))
        events.append(("message_stop", {"type": "message_stop"}))
        return events

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"  # chunked streaming, so a cut connection looks like a real network failure

            def log_message(self, *args: object) -> None:  # keep test output quiet
                pass

            def do_POST(self) -> None:  # noqa: N802 (http.server naming)
                raw = self.rfile.read(int(self.headers.get("content-length", 0) or 0))
                try:
                    body = json.loads(raw or b"{}")
                except json.JSONDecodeError:
                    body = {}
                with fake._lock:
                    fake.requests.append(Recorded(self.path, {k.lower(): v for k, v in self.headers.items()},
                                                  raw, body, time.perf_counter()))
                request_id = f"req_fake_{next(fake._ids)}"

                if self.path.rstrip("/").endswith("count_tokens"):
                    self._send_json(200, {"input_tokens": 42}, {"request-id": request_id})
                    return

                turn = fake._next_turn()
                if turn.stall_before_s:
                    time.sleep(turn.stall_before_s)
                model = body.get("model", "model-from-url")
                try:
                    if turn.status != 200:
                        body = {"type": turn.error_type or _ERROR_TYPES.get(turn.status, "api_error"),
                                "message": turn.error_message or f"scripted {turn.status}"}
                        if turn.error_details:
                            body["details"] = turn.error_details
                        error = {"type": "error", "request_id": request_id, "error": body}
                        self._send_json(turn.status, error, {"request-id": request_id, **turn.headers})
                    elif body.get("stream"):
                        self._send_stream(turn, model, request_id)
                    else:
                        self._send_json(200, fake._message_json(turn, model), {"request-id": request_id})
                except (BrokenPipeError, ConnectionResetError):
                    pass  # the client went away (cancellation tests): nothing to do

            def _send_json(self, status: int, payload: dict[str, Any], headers: dict[str, str]) -> None:
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                for key, value in headers.items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(data)

            def _send_stream(self, turn: Turn, model: str, request_id: str) -> None:
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.send_header("transfer-encoding", "chunked")
                self.send_header("request-id", request_id)
                self.end_headers()
                for index, (event_type, data) in enumerate(fake._sse_events(turn, model)):
                    payload = f"event: {event_type}\ndata: {json.dumps(data)}\n\n".encode()
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(payload), payload))
                    self.wfile.flush()
                    if turn.delay_between_events_s:
                        time.sleep(turn.delay_between_events_s)
                    if turn.stall_after_event == index:
                        time.sleep(turn.stall_s)
                    if turn.drop_after_event == index:
                        # Cut the connection without the closing chunk: a mid-stream network failure.
                        self.connection.shutdown(socket.SHUT_RDWR)
                        self.close_connection = True
                        return
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()

        return Handler
