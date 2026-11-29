"""The audit log: a decision and an outcome for every call that reaches the checkpoint.

Events stay in memory for the session summary and tests. When a data root is set, each event is
also appended as one JSON line under `audit/<session_id>.jsonl` (feature list §12, brief §11).
Default redaction is `metadata` (D-10 proposed): object names and operations, no DAX bodies or
full payloads. `full` keeps them for investigations.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

RedactionLevel = Literal["metadata", "full"]

# Keys stripped (or replaced with a size note) at the metadata redaction level.
_SENSITIVE_KEYS = frozenset({
    "expression", "expressions", "query", "prompt", "content", "args", "definitions",
    "message", "messages", "body", "payload", "dax", "text", "instructions",
})


def data_root(path: Path | str | None = None) -> Path:
    """The app's local data root (`%LOCALAPPDATA%\\PBICompanion` on Windows; injectable in tests)."""
    if path is not None:
        return Path(path)
    import os
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "PBICompanion"


def redact_value(value: Any, level: RedactionLevel) -> Any:
    """Return a copy safe for the chosen redaction level."""
    if level == "full":
        return value
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if key in _SENSITIVE_KEYS:
                if isinstance(item, str):
                    out[key] = f"<redacted:{len(item)} chars>"
                elif isinstance(item, (list, dict)):
                    out[key] = f"<redacted:{type(item).__name__}>"
                else:
                    out[key] = "<redacted>"
            else:
                out[key] = redact_value(item, level)
        return out
    if isinstance(value, list):
        return [redact_value(item, level) for item in value]
    return value


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Load JSONL events, skipping a malformed trailing line (crash mid-write)."""
    if not path.exists():
        return []
    events: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            break  # partial last line: ignore it and stop
    return events


@dataclass
class AuditLog:
    """Paired decision and outcome events, in memory, optionally durable on disk."""

    events: list[dict[str, Any]] = field(default_factory=list)
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    root: Path | None = None
    redaction: RedactionLevel = "metadata"
    hash_chain: bool = True
    _prev_hash: str = field(default="", repr=False)

    @property
    def path(self) -> Path | None:
        if self.root is None:
            return None
        return Path(self.root) / "audit" / f"{self.session_id}.jsonl"

    def add(self, **event: Any) -> dict[str, Any]:
        """Append one event in memory and, when a root is set, one JSONL line on disk."""
        record = dict(event)
        record.setdefault("session_id", self.session_id)
        record["at"] = time.time()
        record["redaction"] = self.redaction
        stored = redact_value(record, self.redaction)
        if self.hash_chain:
            payload = json.dumps(stored, sort_keys=True, default=str)
            digest = hashlib.sha256(f"{self._prev_hash}:{payload}".encode()).hexdigest()
            stored["prev_hash"] = self._prev_hash
            stored["hash"] = digest
            self._prev_hash = digest
        self.events.append(stored)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(stored, default=str) + "\n")
                handle.flush()
        return stored

    def outcomes(self, call_id: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e["event"] == "outcome" and e["call_id"] == call_id]

    def status_of(self, call_id: str) -> str | None:
        """The latest outcome recorded for a call."""
        outcomes = self.outcomes(call_id)
        return outcomes[-1]["status"] if outcomes else None

    def reason_of(self, call_id: str) -> str:
        outcomes = self.outcomes(call_id)
        return outcomes[-1].get("reason", "") if outcomes else ""

    def all_paired(self) -> bool:
        """Every decision has exactly one outcome after it (other event kinds are ignored)."""
        open_calls: list[str] = []
        for event in self.events:
            if event["event"] not in ("decision", "outcome"):
                continue
            if event["event"] == "decision":
                open_calls.append(event["call_id"])
            elif event["call_id"] in open_calls:
                open_calls.remove(event["call_id"])
            else:
                return False
        return not open_calls
