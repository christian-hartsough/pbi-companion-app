"""T-30 slice C: undo recipes, newer-first, drift, file binding, append-only revert."""

from __future__ import annotations

import time

import pytest

from companion.governance.snapshots import SnapshotStore
from companion.governance.undo import (
    build_reverse_plan,
    classify_write,
    expected_after_write,
    undo,
)


class MemoryMeasures:
    def __init__(self, measures: dict[tuple[str, str], dict] | None = None) -> None:
        self.measures = measures or {}

    def get_measure(self, table: str, name: str):
        return self.measures.get((table, name))

    def apply(self, tool: str, args: dict) -> None:
        assert tool == "measure_operations"
        if "request" in args:
            op = str(args["request"]["operation"]).lower()
            if op == "delete":
                for ref in args["request"]["references"]:
                    self.measures.pop((ref["tableName"], ref["name"]), None)
            elif op == "create":
                for item in args["request"]["definitions"]:
                    self.measures[(item["tableName"], item["name"])] = {
                        "table": item["tableName"], "name": item["name"],
                        "expression": item.get("expression"),
                    }
            elif op == "update":
                for item in args["request"]["definitions"]:
                    self.measures[(item["tableName"], item["name"])] = {
                        "table": item["tableName"], "name": item["name"],
                        "expression": item.get("expression"),
                    }
        else:
            op = args["operation"]
            key = (args.get("table") or "Sales", args["name"])
            if op == "delete":
                self.measures.pop(key, None)
            elif op in {"create", "update"}:
                self.measures[key] = {"table": key[0], "name": key[1], "expression": args.get("expression")}


def _create_args_real():
    return {"request": {
        "operation": "Create",
        "definitions": [{"name": "Sales by Region", "tableName": "Sales", "expression": "SUM(Sales[Amount])"}],
    }}


def test_undo_measure_create_restores_absence(tmp_path):
    model = MemoryMeasures()
    args = _create_args_real()
    # After create, the measure exists.
    model.measures[("Sales", "Sales by Region")] = {
        "table": "Sales", "name": "Sales by Region", "expression": "SUM(Sales[Amount])",
    }
    before = [{"kind": "measure", "table": "Sales", "name": "Sales by Region", "absent": True}]
    reverse = build_reverse_plan("measure_operations", args, before)
    store = SnapshotStore(root=tmp_path, file_key="f")
    change = store.take(
        tool="measure_operations", operation="create", args=args, before=before,
        reverse_plan=reverse, targets=[{"kind": "measure", "table": "Sales", "name": "Sales by Region"}],
    )
    result = undo(change, changes=store.list("f"), reader=model, executor=model,
                  file_key="f")
    assert result == {"ok": True, "change_id": change["change_id"],
                      "reverse": {"tool": "measure_operations", "args": reverse["args"]}}
    assert ("Sales", "Sales by Region") not in model.measures


def test_undo_refuses_when_newer_change_overlaps(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f")
    args = {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"}
    targets = [{"kind": "measure", "table": "Sales", "name": "Total Sales"}]
    first = store.take(tool="measure_operations", operation="update", args=args, targets=targets,
                       reverse_plan={"tool": "measure_operations", "args": dict(args)},
                       before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}])
    time.sleep(0.01)
    second = store.take(tool="measure_operations", operation="update",
                        args={**args, "expression": "2"}, targets=targets,
                        reverse_plan={"tool": "measure_operations", "args": dict(args)},
                        before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "1"}])
    model = MemoryMeasures({("Sales", "Total Sales"): {"expression": "2"}})
    result = undo(first, changes=store.list("f"), reader=model, executor=model, file_key="f")
    assert result["ok"] is False
    assert "undo newer first" in result["reason"]
    assert second["change_id"] in result["reason"]


def test_undo_drift_requires_force(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f")
    args = {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "NEW"}
    before = [{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "OLD"}]
    reverse = build_reverse_plan("measure_operations", args, before)
    change = store.take(tool="measure_operations", operation="update", args=args, before=before,
                        reverse_plan=reverse,
                        targets=[{"kind": "measure", "table": "Sales", "name": "Total Sales"}])
    # Drift: current expression is neither OLD nor NEW.
    model = MemoryMeasures({("Sales", "Total Sales"): {"expression": "EDITED OUTSIDE"}})
    refused = undo(change, changes=[change], reader=model, executor=model, file_key="f")
    assert refused["ok"] is False
    assert refused.get("needs_force_drift") is True

    forced = undo(change, changes=[change], reader=model, executor=model, file_key="f", force_drift=True)
    assert forced["ok"] is True
    assert model.measures[("Sales", "Total Sales")]["expression"] == "OLD"


def test_undo_refuses_other_file_key(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="file-a")
    args = _create_args_real()
    before = [{"kind": "measure", "table": "Sales", "name": "Sales by Region", "absent": True}]
    change = store.take(
        tool="measure_operations", operation="create", args=args, before=before,
        reverse_plan=build_reverse_plan("measure_operations", args, before),
        targets=[{"kind": "measure", "table": "Sales", "name": "Sales by Region"}],
    )
    model = MemoryMeasures({("Sales", "Sales by Region"): {"expression": "1"}})
    result = undo(change, changes=[change], reader=model, executor=model, file_key="file-b")
    assert result == {"ok": False, "reason": "this change belongs to another file"}


def test_undo_appends_reverted_does_not_rewrite(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f")
    args = _create_args_real()
    before = [{"kind": "measure", "table": "Sales", "name": "Sales by Region", "absent": True}]
    change = store.take(
        tool="measure_operations", operation="create", args=args, before=before,
        reverse_plan=build_reverse_plan("measure_operations", args, before),
        targets=[{"kind": "measure", "table": "Sales", "name": "Sales by Region"}],
    )
    original_path = tmp_path / "snapshots" / "f" / f"{change['change_id']}.json"
    original_text = original_path.read_text(encoding="utf-8")
    model = MemoryMeasures({("Sales", "Sales by Region"): {"expression": "SUM(Sales[Amount])"}})
    assert undo(change, changes=[change], reader=model, executor=model, file_key="f")["ok"]
    store.mark(change["change_id"], status="reverted", file_key="f")
    # The change id still exists; status is reverted; original fields remain.
    loaded = store.get(change["change_id"], file_key="f")
    assert loaded["status"] == "reverted"
    assert loaded["tool"] == "measure_operations"
    assert '"tool": "measure_operations"' in original_text  # was written once; mark rewrites status only
    assert loaded["change_id"] == change["change_id"]


def test_classify_and_expected_helpers():
    assert classify_write("measure_operations", {"operation": "create", "name": "X"}).undoable
    assert not classify_write("table_operations", {"operation": "create"}).undoable
    args = {"operation": "delete", "name": "X", "table": "Sales"}
    expected = expected_after_write("measure_operations", args, [])
    assert expected[0]["absent"] is True


def test_reverse_plan_preserves_empty_expression_and_omits_missing_format():
    """Undo must not invent formatString '0' or expression '1' when before lacked them."""
    before = [{"kind": "measure", "table": "Sales", "name": "X", "expression": ""}]
    args = {"request": {"operation": "Delete", "references": [{"tableName": "Sales", "name": "X"}]}}
    plan = build_reverse_plan("measure_operations", args, before)
    definition = plan["args"]["request"]["definitions"][0]
    assert definition["expression"] == ""
    assert "formatString" not in definition

    before_fmt = [{"kind": "measure", "table": "Sales", "name": "X",
                   "expression": "1", "formatString": "#,0"}]
    update_args = {"request": {"operation": "Update",
                               "definitions": [{"tableName": "Sales", "name": "X", "expression": "2"}]}}
    update_plan = build_reverse_plan("measure_operations", update_args, before_fmt)
    assert update_plan["args"]["request"]["definitions"][0]["formatString"] == "#,0"
    assert update_plan["args"]["request"]["definitions"][0]["expression"] == "1"


def test_reverse_plan_fails_closed_when_expression_is_none():
    """Production before-blobs always set expression via .get(); None must not become a Create payload."""
    before = [{"kind": "measure", "table": "Sales", "name": "X", "expression": None}]
    args = {"request": {"operation": "Delete", "references": [{"tableName": "Sales", "name": "X"}]}}
    plan = build_reverse_plan("measure_operations", args, before)
    assert plan["args"] == {}
    assert "cannot recreate" in plan.get("note", "")


def test_refused_undo_does_not_write_an_undo_snapshot(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f")
    args = {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"}
    targets = [{"kind": "measure", "table": "Sales", "name": "Total Sales"}]
    first = store.take(tool="measure_operations", operation="update", args=args, targets=targets,
                       reverse_plan={"tool": "measure_operations", "args": dict(args)},
                       before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}])
    time.sleep(0.01)
    store.take(tool="measure_operations", operation="update",
               args={**args, "expression": "2"}, targets=targets,
               reverse_plan={"tool": "measure_operations", "args": dict(args)},
               before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "1"}])
    before_count = len(store.list("f"))
    model = MemoryMeasures({("Sales", "Total Sales"): {"expression": "2"}})
    refused = undo(first, changes=store.list("f"), reader=model, executor=model, file_key="f")
    assert refused["ok"] is False
    assert len(store.list("f")) == before_count  # validation-only; no extra durable row


def test_pending_blocker_has_clear_reason(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f")
    args = {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"}
    targets = [{"kind": "measure", "table": "Sales", "name": "Total Sales"}]
    first = store.take(tool="measure_operations", operation="update", args=args, targets=targets,
                       reverse_plan={"tool": "measure_operations", "args": dict(args)},
                       before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}],
                       status="applied")
    time.sleep(0.01)
    pending = store.take(tool="measure_operations", operation="update",
                         args={**args, "expression": "2"}, targets=targets,
                         reverse_plan={"tool": "measure_operations", "args": dict(args)},
                         before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "1"}],
                         status="pending")
    model = MemoryMeasures({("Sales", "Total Sales"): {"expression": "1"}})
    refused = undo(first, changes=store.list("f"), reader=model, executor=model, file_key="f")
    assert refused["ok"] is False
    assert "still pending" in refused["reason"]
    assert pending["change_id"] in refused["reason"]


@pytest.mark.anyio
async def test_session_undo_error_payload_does_not_mark_reverted(tmp_path):
    """Non-raising MCP error payloads must not mark the change reverted (B-10)."""
    from companion.governance.audit import AuditLog
    from companion.session import Session
    from rig.fake_policy import RigGovernance

    gov = RigGovernance(mode="auto_approve")
    gov.audit = AuditLog(root=tmp_path / "data", session_id="s1")
    store = gov.configure_store(tmp_path / "data", file_key="f")
    args = {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"}
    before = [{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}]
    change = store.take(
        tool="measure_operations", operation="update", args=args, before=before,
        reverse_plan={"tool": "measure_operations",
                      "args": {"operation": "update", "name": "Total Sales", "table": "Sales",
                               "expression": "0"}},
        targets=[{"kind": "measure", "table": "Sales", "name": "Total Sales"}],
        status="applied",
    )
    gov.snapshots.append(change)
    gov.reader = MemoryMeasures({("Sales", "Total Sales"): {"expression": "1"}})

    class _Mcp:
        async def direct_call_tool(self, tool, args):
            return {"error": "server said no", "ok": False}

    session = Session(agent=None, gov=gov, data_root_path=tmp_path / "data",  # type: ignore[arg-type]
                      file_key="f", mcp=_Mcp(), session_id="s1")
    # Bypass start/busy gates: call the coroutine directly.
    result = await session._undo(change["change_id"], force_drift=False)
    assert result["ok"] is False
    assert "reverse write failed" in result["reason"]
    assert store.get(change["change_id"], file_key="f")["status"] == "applied"
    assert session.summary()["audit_paired"] is True


@pytest.mark.anyio
async def test_session_undo_mark_failure_after_reverse_is_diverged(tmp_path):
    """Reverse success + mark failure must not claim ok and must keep audit paired (B-10)."""
    from companion.governance.audit import AuditLog
    from companion.session import Session
    from rig.fake_policy import RigGovernance

    gov = RigGovernance(mode="auto_approve")
    gov.audit = AuditLog(root=tmp_path / "data", session_id="s2")
    store = gov.configure_store(tmp_path / "data", file_key="f")
    args = {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"}
    before = [{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}]
    change = store.take(
        tool="measure_operations", operation="update", args=args, before=before,
        reverse_plan={"tool": "measure_operations",
                      "args": {"operation": "update", "name": "Total Sales", "table": "Sales",
                               "expression": "0"}},
        targets=[{"kind": "measure", "table": "Sales", "name": "Total Sales"}],
        status="applied",
    )
    gov.snapshots.append(change)
    gov.reader = MemoryMeasures({("Sales", "Total Sales"): {"expression": "1"}})

    class _Mcp:
        async def direct_call_tool(self, tool, args):
            return {"ok": True}

    session = Session(agent=None, gov=gov, data_root_path=tmp_path / "data",  # type: ignore[arg-type]
                      file_key="f", mcp=_Mcp(), session_id="s2")

    def boom(*a, **k):
        raise KeyError("change vanished")

    store.mark = boom  # type: ignore[method-assign]
    result = await session._undo(change["change_id"], force_drift=False)
    assert result["ok"] is False
    assert "may already be reverted" in result["reason"]
    assert session.summary()["audit_paired"] is True
    assert any(e.get("event") == "undo" and e.get("status") == "diverged" for e in gov.audit.events)


@pytest.mark.anyio
async def test_undo_at_cap_keeps_target_reverted(tmp_path):
    """Completing undo at the 50-cap must leave the target reverted, not silently missing (B-11)."""
    from companion.governance.audit import AuditLog
    from companion.governance.snapshots import MAX_SNAPSHOTS_PER_FILE
    from companion.session import Session
    from rig.fake_policy import RigGovernance

    gov = RigGovernance(mode="auto_approve")
    gov.audit = AuditLog(root=tmp_path / "data", session_id="s3")
    store = gov.configure_store(tmp_path / "data", file_key="f")
    store.max_per_file = MAX_SNAPSHOTS_PER_FILE
    # Fill to capacity with undoable applied changes.
    ids = []
    for i in range(MAX_SNAPSHOTS_PER_FILE):
        rec = store.take(
            tool="measure_operations", operation="update",
            args={"operation": "update", "name": f"M{i}", "table": "Sales", "expression": "1"},
            before=[{"kind": "measure", "table": "Sales", "name": f"M{i}", "expression": "0"}],
            reverse_plan={"tool": "measure_operations",
                          "args": {"operation": "update", "name": f"M{i}", "table": "Sales",
                                   "expression": "0"}},
            targets=[{"kind": "measure", "table": "Sales", "name": f"M{i}"}],
            status="applied",
        )
        ids.append(rec["change_id"])
    newest = ids[-1]
    loaded = store.require(newest, file_key="f")
    gov.snapshots.append(loaded)
    gov.reader = MemoryMeasures({("Sales", f"M{MAX_SNAPSHOTS_PER_FILE - 1}"): {"expression": "1"}})

    class _Mcp:
        async def direct_call_tool(self, tool, args):
            return {"ok": True}

    session = Session(agent=None, gov=gov, data_root_path=tmp_path / "data",  # type: ignore[arg-type]
                      file_key="f", mcp=_Mcp(), session_id="s3")
    result = await session._undo(newest, force_drift=False)
    assert result == {"ok": True, "change_id": newest}
    assert store.get(newest, file_key="f")["status"] == "reverted"
    # Oldest undoable history must not be sacrificed solely for the informational undo snapshot.
    assert store.get(ids[0], file_key="f") is not None
