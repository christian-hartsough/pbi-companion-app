"""Prototype of the app's governance layer: the single checkpoint every tool call passes through.

Spike code. It exists to find out whether Pydantic AI's toolset hooks can carry the controls in
the Enterprise Readiness Brief (§4 egress tiers, §8 governance) and ADR-0001. It deliberately
imports nothing provider-specific (ADR-0004): the same layer must work for Claude now and a
ChatGPT version later.

Controls implemented here:
- deny-by-default tool visibility, with data tools hidden below egress tier 2;
- argument-level classification (one Power BI tool both reads and writes) and a runtime guard;
- mode and policy re-checked when a call executes, not only when it was proposed;
- an approval ledger of our own, bound to the exact arguments and usable once;
- a pre-change snapshot that fails closed, a per-tool timeout, and paired audit events.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic_ai import ApprovalRequired, RunContext, ToolApproved, ToolDenied, ToolFailed, ToolsetTool, WrapperToolset
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import OutputTokenLimitExceeded

Mode = Literal["read_only", "standard", "auto_approve"]

# How the fake Power BI tools are classified. In the product this comes from policy files.
WRITE_OPERATIONS: dict[str, set[str]] = {"measure_operations": {"create", "update", "delete"}}
DATA_TOOLS = {"dax_query_operations"}  # tools whose results are model data (class C2)
ALLOWLIST = {"measure_operations", "dax_query_operations", "connection_operations", "hang_for_test"}


def _normalized(args: dict[str, Any]) -> dict[str, Any]:
    """Drop unset (None) arguments so the same call digests the same before and after validation."""
    return {key: value for key, value in args.items() if value is not None}


def args_digest(tool_name: str, args: dict[str, Any]) -> str:
    """A stable fingerprint of exactly what a call would do."""
    payload = json.dumps({"tool": tool_name, "args": _normalized(args)}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


@dataclass
class ApprovalLedger:
    """Our own record of what a person approved: bound to the call ID and the exact arguments, single use.

    Pydantic AI's `tool_call_approved` flag only says that the resume path *claimed* approval.
    A write runs only if this ledger agrees, so a bug or a forged resume can't approve on its own.
    """

    pending: dict[str, tuple[str, str]] = field(default_factory=dict)  # call_id -> (tool, digest shown to the person)
    approved: dict[str, str] = field(default_factory=dict)             # call_id -> digest the person approved
    consumed: set[str] = field(default_factory=set)

    def request(self, call_id: str, tool_name: str, args: dict[str, Any]) -> str:
        digest = args_digest(tool_name, args)
        self.pending[call_id] = (tool_name, digest)
        return digest

    def approve(self, call_id: str, *, override_args: dict[str, Any] | None = None) -> ToolApproved | bool:
        """Called only by the UI path, when a person clicks Approve (optionally after editing the change)."""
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


@dataclass
class AuditLog:
    """Paired decision and outcome events for every call that reaches the checkpoint."""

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


@dataclass
class Governance:
    """Session state plus the policy decisions the checkpoint makes."""

    mode: Mode = "standard"
    egress_tier: int = 1
    tool_timeout_s: float = 30.0
    snapshot_fails: bool = False  # test switch: simulate an unavailable snapshot store
    ledger: ApprovalLedger = field(default_factory=ApprovalLedger)
    audit: AuditLog = field(default_factory=AuditLog)
    snapshots: list[dict[str, Any]] = field(default_factory=list)

    def visible(self, tool_name: str) -> bool:
        """Deny by default; hide data tools below egress tier 2."""
        if tool_name not in ALLOWLIST:
            return False
        return not (tool_name in DATA_TOOLS and self.egress_tier < 2)

    def operation_of(self, args: dict[str, Any]) -> Any:
        """The operation a call asks for. The fake takes it at the top level; Microsoft's real server nests it."""
        return args.get("operation")

    def is_write(self, tool_name: str, args: dict[str, Any]) -> bool:
        return args.get("operation") in WRITE_OPERATIONS.get(tool_name, set())

    def guard(self, tool_name: str, args: dict[str, Any]) -> str | None:
        """Runtime guard: argument-level checks. Returns a refusal reason, or None."""
        if tool_name == "connection_operations" and args.get("operation") == "connect":
            if not str(args.get("target") or "").startswith("localhost:"):
                return "remote connections are blocked in v1; only local Power BI Desktop models"
        return None

    def take_snapshot(self, tool_name: str, args: dict[str, Any]) -> None:
        if self.snapshot_fails:
            raise RuntimeError("snapshot store unavailable")
        self.snapshots.append({"tool": tool_name, "args": dict(args), "at": time.time()})


@dataclass
class GovernedToolset(WrapperToolset[Any]):
    """Wraps the Power BI MCP toolset. Every model tool call passes through `call_tool` here."""

    gov: Governance = field(default_factory=Governance)

    async def get_tools(self, ctx: RunContext[Any]) -> dict[str, ToolsetTool[Any]]:
        tools = await self.wrapped.get_tools(ctx)
        return {name: tool for name, tool in tools.items() if self.gov.visible(name)}

    async def call_tool(self, name: str, tool_args: dict[str, Any], ctx: RunContext[Any], tool: ToolsetTool[Any]) -> Any:
        gov = self.gov
        call_id = ctx.tool_call_id or "unknown"
        operation = gov.operation_of(tool_args)
        started = time.perf_counter()

        def outcome(status: str, reason: str = "") -> None:
            gov.audit.add(event="outcome", call_id=call_id, tool=name, operation=operation, status=status,
                          reason=reason, duration_ms=round((time.perf_counter() - started) * 1000, 1))

        gov.audit.add(event="decision", call_id=call_id, tool=name, operation=operation, mode=gov.mode,
                      tier=gov.egress_tier, approved_flag=ctx.tool_call_approved)

        # 1. Re-check policy at execution time: a mode or tier change since the proposal still applies.
        refusal = None
        if not gov.visible(name):
            refusal = "this tool is not allowed by policy"
        elif guard_reason := gov.guard(name, tool_args):
            refusal = guard_reason
        elif gov.is_write(name, tool_args) and gov.mode == "read_only":
            refusal = "Read only mode is on, so model changes are disabled"
        if refusal:
            outcome("refused", refusal)
            raise ToolFailed(f"Not done: {refusal}.")

        # 2. Writes: a person approves (standard mode), then a snapshot is taken (all modes).
        if gov.is_write(name, tool_args):
            if gov.mode == "standard":
                if not ctx.tool_call_approved:
                    digest = gov.ledger.request(call_id, name, tool_args)
                    outcome("awaiting_approval")
                    raise ApprovalRequired(metadata={"args_digest": digest})
                if problem := gov.ledger.consume(call_id, name, tool_args):
                    outcome("refused", problem)
                    raise ToolFailed(f"Change not applied: {problem}.")
            try:
                gov.take_snapshot(name, tool_args)
            except Exception as exc:  # fail closed: no snapshot, no write
                outcome("refused", f"snapshot failed: {exc}")
                raise ToolFailed("Change not applied: the pre-change snapshot failed.") from exc

        # 3. Execute with a timeout, and record the outcome either way.
        try:
            result = await asyncio.wait_for(super().call_tool(name, tool_args, ctx, tool), timeout=gov.tool_timeout_s)
        except TimeoutError as exc:
            outcome("timeout", f"no answer within {gov.tool_timeout_s}s")
            raise ToolFailed(f"The tool did not answer within {gov.tool_timeout_s} seconds.") from exc
        except Exception as exc:
            outcome("failed", str(exc)[:200])
            raise
        outcome("ok")
        return result


@dataclass
class GovernanceHooks(AbstractCapability[Any]):
    """Run-level hooks for what the toolset checkpoint can't see.

    - A response that hits the output limit stops the run (endpoint spec §9: offer Continue rather
      than re-asking). Pydantic AI's default would re-ask the model about a cut-off tool call.
    - Tool calls whose arguments fail validation never reach `GovernedToolset.call_tool`, so they
      are audited here; the error is re-raised so the model can still correct itself.
    """

    gov: Governance = field(default_factory=Governance)

    async def after_model_request(self, ctx: RunContext[Any], *, request_context: Any, response: Any) -> Any:
        if response.finish_reason == "length":
            self.gov.audit.add(event="stop", call_id="-", status="output_limit", reason="the response hit max_tokens")
            raise OutputTokenLimitExceeded("The response hit the output limit. Offer Continue instead of re-asking.")
        return response

    async def on_tool_validate_error(self, ctx: RunContext[Any], *, call: Any, tool_def: Any, args: Any, error: Any) -> Any:
        self.gov.audit.add(event="rejected_before_checkpoint", call_id=call.tool_call_id, tool=call.tool_name,
                           status="invalid_arguments", reason=str(error)[:200])
        raise error
