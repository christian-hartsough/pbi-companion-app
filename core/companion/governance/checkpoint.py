"""The checkpoint: the single place every tool call passes through before it reaches Power BI.

It implements the controls in the Enterprise Readiness Brief (§4 egress tiers, §8 governance) and ADR-0001:
- deny-by-default tool visibility, with data tools hidden below egress tier 2;
- argument-level classification (one Power BI tool both reads and writes) and a runtime guard;
- mode and policy re-checked when a call executes, not only when it was proposed;
- an approval ledger of our own, bound to the exact arguments and usable once;
- a pre-change snapshot that fails closed, a per-tool timeout, and paired audit events.

What counts as a read, a write or data is a policy, supplied by a subclass of `Governance`: Microsoft's real
server has one (`companion.powerbi.policy`), and the test rig has one for its fake server. This module imports
nothing provider-specific (ADR-0004): the same layer works for Claude now and a ChatGPT version later.
"""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic_ai import ApprovalRequired, RunContext, ToolFailed, ToolsetTool, WrapperToolset
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import OutputTokenLimitExceeded

from .audit import AuditLog
from .ledger import ApprovalLedger

Mode = Literal["read_only", "standard", "auto_approve"]


@dataclass
class Governance(ABC):
    """Session state, plus the policy decisions the checkpoint makes. A subclass supplies the classification."""

    mode: Mode = "standard"
    egress_tier: int = 1
    tool_timeout_s: float = 30.0
    snapshot_fails: bool = False  # test switch: simulate an unavailable snapshot store
    ledger: ApprovalLedger = field(default_factory=ApprovalLedger)
    audit: AuditLog = field(default_factory=AuditLog)
    snapshots: list[dict[str, Any]] = field(default_factory=list)

    @abstractmethod
    def visible(self, tool_name: str) -> bool:
        """Deny by default: only tools the policy lists are shown to the model, at this egress tier."""

    @abstractmethod
    def operation_of(self, args: dict[str, Any]) -> Any:
        """The operation a call asks for, for the audit record. Each server puts it somewhere different."""

    @abstractmethod
    def is_write(self, tool_name: str, args: dict[str, Any]) -> bool:
        """True if this call would change the model."""

    @abstractmethod
    def guard(self, tool_name: str, args: dict[str, Any]) -> str | None:
        """Runtime guard: argument-level checks. Returns a refusal reason, or None."""

    def take_snapshot(self, tool_name: str, args: dict[str, Any]) -> None:
        """Record what is about to change. In memory for now: the undo store comes with undo."""
        if self.snapshot_fails:
            raise RuntimeError("snapshot store unavailable")
        self.snapshots.append({"tool": tool_name, "args": dict(args), "at": time.time()})


@dataclass
class GovernedToolset(WrapperToolset[Any]):
    """Wraps the Power BI MCP toolset. Every model tool call passes through `call_tool` here."""

    gov: Governance = None  # type: ignore[assignment]  # required: a toolset without governance must not exist

    def __post_init__(self) -> None:
        if self.gov is None:
            raise TypeError("GovernedToolset needs a Governance policy")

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

    gov: Governance = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.gov is None:
            raise TypeError("GovernanceHooks needs a Governance policy")

    async def after_model_request(self, ctx: RunContext[Any], *, request_context: Any, response: Any) -> Any:
        if response.finish_reason == "length":
            self.gov.audit.add(event="stop", call_id="-", status="output_limit", reason="the response hit max_tokens")
            raise OutputTokenLimitExceeded("The response hit the output limit. Offer Continue instead of re-asking.")
        return response

    async def on_tool_validate_error(self, ctx: RunContext[Any], *, call: Any, tool_def: Any, args: Any, error: Any) -> Any:
        self.gov.audit.add(event="rejected_before_checkpoint", call_id=call.tool_call_id, tool=call.tool_name,
                           status="invalid_arguments", reason=str(error)[:200])
        raise error
