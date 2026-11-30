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
from pathlib import Path
from typing import Any, Literal

from pydantic_ai import ApprovalRequired, RunContext, ToolFailed, ToolsetTool, WrapperToolset
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import OutputTokenLimitExceeded

from .audit import AuditLog
from .ledger import ApprovalLedger, args_digest
from .snapshots import SnapshotStore
from .undo import SnapshotReader, build_reverse_plan, classify_write, measure_targets, read_before

Mode = Literal["read_only", "standard", "auto_approve"]


def mcp_result_failed(result: Any) -> str | None:
    """Map a non-raising MCP error payload to a failure reason, or None if the call looks ok.

    Used on both the forward write path (B-09) and undo reverse (B-10): Microsoft / Contoso
    replies can return `success=false` or `{error: ...}` without raising.
    """
    if not isinstance(result, dict):
        return None
    if result.get("isError") is True or result.get("is_error") is True:
        return str(result.get("error") or result.get("message") or "MCP tool reported an error")[:200]
    if "error" in result and result.get("ok") is not True:
        err = result.get("error")
        if err:
            return str(err)[:200]
    if result.get("success") is False:
        return str(result.get("message") or result.get("error") or "MCP tool reported success=false")[:200]
    return None


def measure_dicts_from_get_reply(result: Any) -> list[dict[str, Any]]:
    """Measure objects from a measure_operations Get reply.

    Microsoft's server (1.0.1) returns Get as `results: [{data: {name, expression, ...}}]` with no
    top-level `data`. The Contoso fake and List replies use top-level `data: [{...}]`. Reading only
    `data` makes a successful real Get look empty and fail-closes Approve as measure-not-found.
    """
    if not isinstance(result, dict):
        return []
    items: list[dict[str, Any]] = []
    results = result.get("results")
    if isinstance(results, list):
        for entry in results:
            if not isinstance(entry, dict):
                continue
            payload = entry.get("data")
            if isinstance(payload, dict) and (payload.get("name") is not None
                                              or payload.get("expression") is not None):
                items.append(payload)
        if items:
            return items
    data = result.get("data")
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and (item.get("name") is not None
                                           or item.get("expression") is not None):
                items.append(item)
    elif isinstance(data, dict) and (data.get("name") is not None or data.get("expression") is not None):
        items.append(data)
    return items


async def fetch_before_via_mcp(mcp: Any, tool_name: str, args: dict[str, Any]) -> list[dict[str, Any]]:
    """Read current measure state through the MCP toolset (app-side, not model-visible).

    After `ensure_fresh("snapshot")` the write args are rebound to the new pin. The pre-change Get
    must use that same `connectionName`: omitting it lets the server fall back to an implicit /
    stale session and return empty success, which fail-closes as measure-not-found.
    """
    if tool_name != "measure_operations":
        return []
    request = args.get("request") if isinstance(args.get("request"), dict) else None
    op = str((request or {}).get("operation") if request is not None
             else args.get("operation") or "").strip().lower()
    pinned = (request or {}).get("connectionName") if request is not None else None
    targets = measure_targets(args)
    before: list[dict[str, Any]] = []
    for target in targets:
        table, name = target["table"], target["name"]
        if request is not None:
            get_request: dict[str, Any] = {
                "operation": "Get",
                "references": [{"tableName": table, "name": name}],
            }
            if pinned:
                get_request["connectionName"] = pinned
            result = await mcp.direct_call_tool("measure_operations", {"request": get_request})
            items = measure_dicts_from_get_reply(result)
            if items:
                item = items[0]
                before.append({"kind": "measure", "table": table, "name": name,
                               "expression": item.get("expression"), "formatString": item.get("formatString")})
            elif op in {"update", "delete"}:
                raise RuntimeError(f"measure {table!r}/{name!r} not found before {op}")
            else:
                before.append({"kind": "measure", "table": table, "name": name, "absent": True})
        else:
            result = await mcp.direct_call_tool("measure_operations", {
                "operation": "get", "name": name, "table": table,
            })
            expr = result.get("expression") if isinstance(result, dict) else None
            if expr is not None:
                before.append({"kind": "measure", "table": (result or {}).get("table") or table, "name": name,
                               "expression": expr})
            elif op in {"update", "delete"}:
                # Invented-shape Get returns a shell for known names; keep whatever we got.
                before.append({"kind": "measure", "table": table or "Sales", "name": name, "expression": expr})
            else:
                before.append({"kind": "measure", "table": table, "name": name, "absent": True})
    return before


@dataclass
class Governance(ABC):
    """Session state, plus the policy decisions the checkpoint makes. A subclass supplies the classification."""

    mode: Mode = "standard"
    egress_tier: int = 1
    tool_timeout_s: float = 30.0
    snapshot_fails: bool = False  # test switch: simulate an unavailable snapshot store
    ledger: ApprovalLedger = field(default_factory=ApprovalLedger)
    audit: AuditLog = field(default_factory=AuditLog)
    snapshots: list[dict[str, Any]] = field(default_factory=list)  # in-session mirror of durable records
    snapshot_store: SnapshotStore | None = None
    file_key: str = "default"
    reader: SnapshotReader | None = None  # injected; tests and Session supply one
    # Test-only before-state override. Production call_tool never reads or writes this field;
    # concurrent writes pass before as a local parameter into take_snapshot (B-08).
    injected_before: list[dict[str, Any]] | None = None
    # App-managed Desktop connection (row 28). When set, T-25 reconnects before snapshot (row 54).
    connection_holder: Any | None = None

    def configure_store(self, root: Path | str, *, file_key: str | None = None) -> SnapshotStore:
        """Attach a durable snapshot store under the app data root."""
        key = file_key or self.file_key
        self.file_key = key
        self.snapshot_store = SnapshotStore(root=Path(root), file_key=key)
        return self.snapshot_store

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

    def take_snapshot(self, tool_name: str, args: dict[str, Any], *, call_id: str = "",
                      before: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Record what is about to change. Fail closed if the store (or test switch) is unavailable.

        `before` is per-call. When omitted, a test may set `injected_before`; otherwise the reader runs.
        Undoable writes start as `pending` until the MCP write succeeds (then `applied`) or fails (`failed`).
        """
        if self.snapshot_fails:
            raise RuntimeError("snapshot store unavailable")
        recipe = classify_write(tool_name, args)
        if before is not None:
            before_state = list(before)
        elif self.injected_before is not None:
            before_state = list(self.injected_before)
        else:
            before_state = read_before(self.reader, tool_name, args)
        reverse = build_reverse_plan(tool_name, args, before_state) if recipe.undoable else {}
        undoable = recipe.undoable and bool(reverse.get("args"))
        reason = recipe.reason if not undoable else ""
        # pending = snapshot taken, write not yet known to have succeeded (B-09).
        status = "pending" if undoable else "no_auto_undo"
        record: dict[str, Any]
        if self.snapshot_store is not None:
            record = self.snapshot_store.take(
                tool=tool_name,
                operation=self.operation_of(args),
                args=args,
                call_id=call_id,
                before=before_state,
                reverse_plan=reverse,
                targets=list(recipe.targets) if recipe.targets else [],
                undoable=undoable,
                reason=reason,
                status=status,
                file_key=self.file_key,
                args_digest=args_digest(tool_name, args),
            )
        else:
            # In-memory only (legacy / early tests without a data root).
            record = {
                "change_id": f"mem-{len(self.snapshots)}",
                "file_key": self.file_key,
                "call_id": call_id,
                "tool": tool_name,
                "operation": self.operation_of(args),
                "args": dict(args),
                "before": before_state,
                "reverse_plan": reverse,
                "targets": list(recipe.targets) if recipe.targets else [],
                "undoable": undoable,
                "reason": reason,
                "status": status,
                "at": time.time(),
                "created_at": time.time(),
            }
        self.snapshots.append(record)
        return record

    def mark_snapshot(self, change_id: str, *, status: str) -> None:
        """Update a durable (or in-memory) snapshot status after the write outcome is known."""
        if self.snapshot_store is not None:
            try:
                self.snapshot_store.mark(change_id, status=status, file_key=self.file_key)
            except KeyError:
                pass  # evicted or never persisted; still mirror below
        for item in self.snapshots:
            if item.get("change_id") == change_id:
                item["status"] = status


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
        pending_change_id: str | None = None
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
                # T-25: fresh model copy before the pre-change read / snapshot (row 54).
                # Rebind connectionName after reconnect so the write hits the new pin, not a dead one.
                if gov.connection_holder is not None:
                    await gov.connection_holder.ensure_fresh("snapshot")
                    tool_args = gov.connection_holder.bind_args(tool_args)
                # Per-call before-state (never a shared Governance field — B-08).
                before: list[dict[str, Any]] | None = None
                if gov.injected_before is not None:
                    before = list(gov.injected_before)
                elif gov.reader is None:
                    try:
                        before = await fetch_before_via_mcp(self.wrapped, name, tool_args)
                    except Exception as exc:
                        recipe = classify_write(name, tool_args)
                        if recipe.undoable:
                            raise RuntimeError(f"pre-change read failed: {exc}") from exc
                        before = []
                record = gov.take_snapshot(name, tool_args, call_id=call_id, before=before)
                if record.get("status") == "pending":
                    pending_change_id = record["change_id"]
            except Exception as exc:  # fail closed: no snapshot, no write
                outcome("refused", f"snapshot failed: {exc}")
                raise ToolFailed("Change not applied: the pre-change snapshot failed.") from exc

        # 3. Execute with a timeout, and record the outcome either way.
        try:
            result = await asyncio.wait_for(super().call_tool(name, tool_args, ctx, tool), timeout=gov.tool_timeout_s)
        except TimeoutError as exc:
            if pending_change_id is not None:
                gov.mark_snapshot(pending_change_id, status="failed")
            outcome("timeout", f"no answer within {gov.tool_timeout_s}s")
            raise ToolFailed(f"The tool did not answer within {gov.tool_timeout_s} seconds.") from exc
        except Exception as exc:
            if pending_change_id is not None:
                gov.mark_snapshot(pending_change_id, status="failed")
            outcome("failed", str(exc)[:200])
            raise
        # Non-raising error payloads are still failures (same contract as undo reverse — B-09).
        if reason := mcp_result_failed(result):
            if pending_change_id is not None:
                gov.mark_snapshot(pending_change_id, status="failed")
            outcome("failed", reason)
            raise ToolFailed(f"Change not applied: {reason}")
        if pending_change_id is not None:
            gov.mark_snapshot(pending_change_id, status="applied")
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
