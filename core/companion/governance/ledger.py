"""The approval ledger: what a person approved, bound to the exact change and usable once.

Pydantic AI's `tool_call_approved` flag only says that the resume path *claimed* approval. A write runs only if
this ledger agrees, so a bug or a forged resume can't approve on its own (ADR-0005 rule 3).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai import ToolApproved, ToolDenied


def _normalized(args: dict[str, Any]) -> dict[str, Any]:
    """Drop unset (None) arguments, so the same call digests the same before and after validation."""
    return {key: value for key, value in args.items() if value is not None}


def args_digest(tool_name: str, args: dict[str, Any]) -> str:
    """A stable fingerprint of exactly what a call would do. The approval card shows it."""
    payload = json.dumps({"tool": tool_name, "args": _normalized(args)}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


@dataclass
class ApprovalLedger:
    """Our own record of approvals: bound to the call ID and the exact arguments, single use."""

    pending: dict[str, tuple[str, str]] = field(default_factory=dict)  # call_id -> (tool, digest shown to the person)
    approved: dict[str, str] = field(default_factory=dict)             # call_id -> digest the person approved
    consumed: set[str] = field(default_factory=set)

    def request(self, call_id: str, tool_name: str, args: dict[str, Any]) -> str:
        """Record that a change waits for a person, and return the fingerprint the card will show."""
        digest = args_digest(tool_name, args)
        self.pending[call_id] = (tool_name, digest)
        return digest

    def approve(self, call_id: str, *, override_args: dict[str, Any] | None = None) -> ToolApproved | bool:
        """Called only by the interface path, when a person clicks Approve (optionally after editing the change)."""
        tool_name, shown_digest = self.pending[call_id]
        if override_args is None:
            self.approved[call_id] = shown_digest
            return True
        self.approved[call_id] = args_digest(tool_name, override_args)
        return ToolApproved(override_args=override_args)

    def deny(self, call_id: str, message: str) -> ToolDenied:
        self.pending.pop(call_id, None)
        return ToolDenied(message)

    def consume(self, call_id: str, tool_name: str, args: dict[str, Any]) -> str | None:
        """Return None if the call may run (and mark the approval used); otherwise why it may not."""
        if call_id in self.consumed:
            return "this approval was already used"
        expected = self.approved.get(call_id)
        if expected is None:
            return "no matching human approval"
        if expected != args_digest(tool_name, args):
            return "the arguments differ from what was approved"
        self.consumed.add(call_id)
        return None
