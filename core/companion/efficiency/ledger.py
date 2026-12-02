"""Append-only usage ledger. Mirrors AuditLog crash-safety; never stores prompts or secrets."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from companion.governance.audit import read_jsonl

from .types import UsageEvent

# Keys that must never appear in persisted usage records (defense in depth).
_FORBIDDEN = frozenset({
    "prompt", "prompts", "content", "message", "messages", "expression", "expressions",
    "query", "args", "payload", "body", "dax", "text", "instructions", "api_key",
    "apiKey", "authorization", "secret", "password", "tool_result", "toolResult",
})


def sanitize_record(record: dict[str, Any]) -> dict[str, Any]:
    """Drop forbidden keys recursively. Efficiency telemetry is counters and ids only."""
    out: dict[str, Any] = {}
    for key, value in record.items():
        if key in _FORBIDDEN or key.lower() in _FORBIDDEN:
            continue
        if isinstance(value, dict):
            out[key] = sanitize_record(value)
        elif isinstance(value, list):
            out[key] = [sanitize_record(v) if isinstance(v, dict) else v for v in value]
        else:
            out[key] = value
    return out


class UsageLedger:
    """In-memory events plus optional JSONL under `root/usage/<session_id>.jsonl`."""

    def __init__(self, *, session_id: str, root: Path | str | None = None) -> None:
        self.session_id = session_id
        self.root = Path(root) if root is not None else None
        self.events: list[dict[str, Any]] = []
        self._seen_keys: set[str] = set()
        self._lock = threading.Lock()
        if self.path is not None and self.path.exists():
            for event in read_jsonl(self.path):
                self.events.append(event)
                key = event.get("idempotency_key")
                if key:
                    self._seen_keys.add(str(key))

    @property
    def path(self) -> Path | None:
        if self.root is None:
            return None
        return Path(self.root) / "usage" / f"{self.session_id}.jsonl"

    def append(self, event: UsageEvent | dict[str, Any]) -> dict[str, Any] | None:
        """Append one event. Duplicate idempotency keys are ignored. Never raises to callers' AI path."""
        try:
            record = event.to_dict() if isinstance(event, UsageEvent) else dict(event)
            record = sanitize_record(record)
            key = record.get("idempotency_key")
            with self._lock:
                if key and str(key) in self._seen_keys:
                    return None
                if key:
                    self._seen_keys.add(str(key))
                self.events.append(record)
                if self.path is not None:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with self.path.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(record, default=str) + "\n")
                        handle.flush()
            return record
        except Exception:
            return None

    def for_session(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.events)

    def for_operation(self, operation_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [e for e in self.events if e.get("operation_id") == operation_id]

    def for_message(self, message_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [e for e in self.events if e.get("message_id") == message_id]
