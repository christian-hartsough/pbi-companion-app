"""Undo recipes, drift checks, and newer-first rules (feature list §12, brief §9).

Measure create / update / delete are the minimum set for the phase-2 exit. Both Microsoft's
`request` shape and the invented-shape rig args are understood. Applying a reverse plan is the
caller's job (Session calls the MCP toolset directly so undo never waits on a second approval).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class SnapshotReader(Protocol):
    """Read current object state for pre-write snapshots and drift checks."""

    def get_measure(self, table: str, name: str) -> dict[str, Any] | None:
        """Return the measure as it is now, or None if it does not exist."""


class UndoExecutor(Protocol):
    """Apply one reverse tool call (app-authored; no approval card)."""

    def apply(self, tool: str, args: dict[str, Any]) -> Any:
        """Run the reverse write. Raise on failure."""


def _request(args: dict[str, Any]) -> dict[str, Any]:
    raw = args.get("request")
    return raw if isinstance(raw, dict) else {}


def _operation(args: dict[str, Any]) -> str:
    if "request" in args:
        return str(_request(args).get("operation") or "").strip().lower()
    return str(args.get("operation") or "").strip().lower()


def _is_real_shape(args: dict[str, Any]) -> bool:
    return isinstance(args.get("request"), dict)


def measure_targets(args: dict[str, Any]) -> list[dict[str, str]]:
    """Object identities this measure write touches."""
    if _is_real_shape(args):
        req = _request(args)
        items = req.get("definitions") or req.get("references") or []
        return [{"kind": "measure", "table": str(i.get("tableName") or ""), "name": str(i.get("name") or "")}
                for i in items if isinstance(i, dict)]
    name = str(args.get("name") or "")
    table = str(args.get("table") or "")
    return [{"kind": "measure", "table": table, "name": name}] if name else []


def targets_overlap(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> bool:
    keys_a = {(t.get("kind"), t.get("table"), t.get("name")) for t in a}
    keys_b = {(t.get("kind"), t.get("table"), t.get("name")) for t in b}
    return bool(keys_a & keys_b)


@dataclass(frozen=True)
class UndoRecipe:
    undoable: bool
    reason: str = ""
    targets: tuple[dict[str, str], ...] = ()
    # reverse_plan is filled when before-state is known (build_reverse_plan).


def classify_write(tool: str, args: dict[str, Any]) -> UndoRecipe:
    """Whether this write has a one-click undo recipe."""
    op = _operation(args)
    if tool == "measure_operations" and op in {"create", "update", "delete"}:
        return UndoRecipe(undoable=True, targets=tuple(measure_targets(args)))
    if tool == "column_operations" and op in {"create", "update", "delete", "rename", "move"}:
        return UndoRecipe(undoable=True, reason="column undo recipe not wired in v1 slice", targets=())
    if tool == "table_operations" and op in {"create", "delete"}:
        return UndoRecipe(undoable=False, reason="table create/delete has no one-click undo")
    if tool == "table_operations" and op in {"update", "rename"}:
        return UndoRecipe(undoable=True, reason="table undo recipe not wired in v1 slice", targets=())
    return UndoRecipe(undoable=False, reason="no auto-undo for this operation")


def read_before(reader: SnapshotReader | None, tool: str, args: dict[str, Any]) -> list[dict[str, Any]]:
    """Current object state before the write. Empty list means absent (e.g. create)."""
    recipe = classify_write(tool, args)
    if not recipe.undoable or tool != "measure_operations":
        return []
    op = _operation(args)
    before: list[dict[str, Any]] = []
    for target in recipe.targets:
        table, name = target["table"], target["name"]
        if reader is None:
            if op in {"update", "delete"}:
                raise RuntimeError("snapshot reader unavailable for undoable write")
            continue
        current = reader.get_measure(table, name)
        if op in {"update", "delete"} and current is None:
            raise RuntimeError(f"measure {table!r}/{name!r} not found before {op}")
        if current is not None:
            before.append({"kind": "measure", "table": table, "name": name,
                           "expression": current.get("expression"), "formatString": current.get("formatString")})
        else:
            before.append({"kind": "measure", "table": table, "name": name, "absent": True})
    return before


def _expression_ready(item: dict[str, Any]) -> bool:
    """True when before-state has a real DAX body (empty string counts; None does not).

    Production before-blobs always set the `expression` key via `.get()`, so a missing capture
    shows up as None, not as a missing key.
    """
    return isinstance(item.get("expression"), str)


def _measure_definition(item: dict[str, Any]) -> dict[str, Any]:
    """Build a Create/Update definition from a before blob — no invented defaults."""
    definition: dict[str, Any] = {"tableName": item["table"], "name": item["name"]}
    if _expression_ready(item):
        definition["expression"] = item["expression"]
    if "formatString" in item and item["formatString"] is not None:
        definition["formatString"] = item["formatString"]
    return definition


def build_reverse_plan(tool: str, args: dict[str, Any], before: list[dict[str, Any]]) -> dict[str, Any]:
    """The tool call that undoes this write."""
    op = _operation(args)
    real = _is_real_shape(args)
    if tool != "measure_operations":
        return {"tool": tool, "args": {}, "note": "no reverse"}

    if op == "create":
        targets = measure_targets(args)
        if real:
            return {"tool": tool, "args": {"request": {
                "operation": "Delete",
                "shouldCascadeDelete": False,
                "references": [{"tableName": t["table"], "name": t["name"]} for t in targets],
            }}}
        t = targets[0] if targets else {"name": args.get("name"), "table": args.get("table")}
        return {"tool": tool, "args": {"operation": "delete", "name": t.get("name"), "table": t.get("table")}}

    if op == "delete":
        if real:
            usable = [item for item in before if not item.get("absent")]
            if not usable or not all(_expression_ready(item) for item in usable):
                return {"tool": tool, "args": {}, "note": "before-state missing expression; cannot recreate"}
            definitions = [_measure_definition(item) for item in usable]
            return {"tool": tool, "args": {"request": {"operation": "Create", "definitions": definitions}}}
        item = before[0] if before else {}
        if not item or item.get("absent") or not _expression_ready(item):
            return {"tool": tool, "args": {}, "note": "before-state missing expression; cannot recreate"}
        return {"tool": tool, "args": {
            "operation": "create", "name": item.get("name"), "table": item.get("table"),
            "expression": item["expression"],
        }}

    if op == "update":
        if real:
            definitions = [_measure_definition(item) for item in before if not item.get("absent")]
            return {"tool": tool, "args": {"request": {"operation": "Update", "definitions": definitions}}}
        item = before[0] if before else {}
        return {"tool": tool, "args": {
            "operation": "update", "name": item.get("name"), "table": item.get("table"),
            "expression": item.get("expression"),
        }}

    return {"tool": tool, "args": {}, "note": f"no reverse for {op}"}


def expected_after_write(tool: str, args: dict[str, Any], before: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What the objects should look like after a successful write (for drift checks)."""
    op = _operation(args)
    if tool != "measure_operations":
        return []
    if op == "create":
        out = []
        if _is_real_shape(args):
            for item in _request(args).get("definitions") or []:
                out.append({"kind": "measure", "table": item.get("tableName"), "name": item.get("name"),
                            "expression": item.get("expression")})
        else:
            out.append({"kind": "measure", "table": args.get("table"), "name": args.get("name"),
                        "expression": args.get("expression")})
        return out
    if op == "delete":
        return [{"kind": "measure", "table": t.get("table"), "name": t.get("name"), "absent": True}
                for t in measure_targets(args)]
    if op == "update":
        if _is_real_shape(args):
            return [{"kind": "measure", "table": i.get("tableName"), "name": i.get("name"),
                     "expression": i.get("expression")} for i in (_request(args).get("definitions") or [])]
        return [{"kind": "measure", "table": args.get("table"), "name": args.get("name"),
                 "expression": args.get("expression")}]
    return list(before)


def check_drift(reader: SnapshotReader, expected: list[dict[str, Any]]) -> str | None:
    """Return a reason if current state does not match `expected`, else None."""
    for item in expected:
        if item.get("kind") != "measure":
            continue
        table, name = str(item.get("table") or ""), str(item.get("name") or "")
        current = reader.get_measure(table, name)
        if item.get("absent"):
            if current is not None:
                return f"measure {table}/{name} still exists (edited outside the app?)"
            continue
        if current is None:
            return f"measure {table}/{name} is missing (edited outside the app?)"
        if "expression" in item and current.get("expression") != item.get("expression"):
            return f"measure {table}/{name} expression drifted"
    return None


# Failed writes never landed; reverted ones are already undone. Neither blocks (B-09).
_NON_BLOCKING_STATUSES = frozenset({"failed", "reverted"})
# Only these may be one-click undone.
_UNDOABLE_STATUSES = frozenset({"applied", "confirmed", "unconfirmed", None})


def newer_blocking(changes: list[dict[str, Any]], change_id: str) -> dict[str, Any] | None:
    """If a later on-model (or still-pending) change overlaps this one's targets, return that later change.

    `failed` records do not block. A stuck `pending` does block (clear reason at the undo gate).
    """
    target = next((c for c in changes if c.get("change_id") == change_id), None)
    if target is None:
        return None
    created = target.get("created_at") or 0
    targets = target.get("targets") or []
    for other in changes:
        if other.get("change_id") == change_id:
            continue
        if other.get("kind") == "status":
            continue
        # Snapshots taken for an undo write are not model edits that block older undos.
        if other.get("operation") == "undo":
            continue
        if other.get("status") in _NON_BLOCKING_STATUSES:
            continue
        if (other.get("created_at") or 0) <= created:
            continue
        if targets_overlap(targets, other.get("targets") or []):
            return other
    return None


def undo(change: dict[str, Any], *, changes: list[dict[str, Any]], reader: SnapshotReader,
         executor: UndoExecutor, force_drift: bool = False, file_key: str) -> dict[str, Any]:
    """Validate and apply one undo. Returns {ok: True} or {ok: False, reason: ...}."""
    if change.get("file_key") != file_key:
        return {"ok": False, "reason": "this change belongs to another file"}
    if change.get("status") == "reverted":
        return {"ok": False, "reason": "this change was already reverted"}
    if not change.get("undoable", True):
        return {"ok": False, "reason": change.get("reason") or "this change has no one-click undo"}
    status = change.get("status")
    if status == "failed":
        return {"ok": False, "reason": "this write failed and never landed; nothing to undo"}
    if status == "pending":
        return {"ok": False, "reason": "this change is still pending; wait for the write to finish"}
    if status not in _UNDOABLE_STATUSES:
        return {"ok": False, "reason": f"change status {status!r} cannot be undone"}

    blocker = newer_blocking(changes, change["change_id"])
    if blocker is not None:
        if blocker.get("status") == "pending":
            return {"ok": False,
                    "reason": f"previous change still pending: {blocker['change_id']}"}
        return {"ok": False, "reason": f"undo newer first: {blocker['change_id']} overlaps"}

    expected = expected_after_write(change["tool"], change.get("args") or {}, change.get("before") or [])
    drift = check_drift(reader, expected)
    if drift and not force_drift:
        return {"ok": False, "reason": drift, "needs_force_drift": True}

    plan = change.get("reverse_plan") or {}
    tool = plan.get("tool") or change["tool"]
    args = plan.get("args") or {}
    if not args:
        return {"ok": False, "reason": "no reverse plan recorded"}
    executor.apply(tool, args)
    return {"ok": True, "change_id": change["change_id"], "reverse": {"tool": tool, "args": args}}
