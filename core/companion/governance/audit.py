"""The audit log: a decision and an outcome for every call that reaches the checkpoint."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AuditLog:
    """Paired decision and outcome events, in memory. Where they are kept on disk is a later task."""

    events: list[dict[str, Any]] = field(default_factory=list)

    def add(self, **event: Any) -> None:
        event["at"] = time.time()
        self.events.append(event)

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
