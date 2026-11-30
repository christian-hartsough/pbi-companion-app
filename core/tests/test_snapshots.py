"""T-30 slice B: durable snapshot store, eviction, fail-closed writes.

Also B-08 / B-09 / B-11 high-severity Bugbot follow-ups: per-call before-state,
pending→applied/failed lifecycle, and protected eviction.
"""

from __future__ import annotations

import asyncio
import inspect

import pytest
from pydantic_ai import DeferredToolResults

import companion.governance.checkpoint as checkpoint_mod
from companion.governance.checkpoint import (
    GovernedToolset,
    fetch_before_via_mcp,
    measure_dicts_from_get_reply,
)
from companion.governance.snapshots import MAX_SNAPSHOTS_PER_FILE, SnapshotStore
from companion.governance.undo import newer_blocking, undo
from rig.fake_anthropic import Turn, text, tool_use
from rig.fake_policy import RigGovernance
from rig.scenario import rig

pytestmark = pytest.mark.anyio


def test_measure_dicts_from_get_reply_microsoft_results_shape():
    """Real server Get nests the measure under results[].data (no top-level data)."""
    reply = {
        "message": "Processed 1 measure(s): 1 succeeded, 0 failed",
        "operation": "Get",
        "results": [{
            "message": "Successfully retrieved measure 'Test Value 2'",
            "data": {
                "tableName": "Fact",
                "name": "Test Value 2",
                "expression": "5",
                "formatString": "0",
            },
        }],
    }
    items = measure_dicts_from_get_reply(reply)
    assert len(items) == 1
    assert items[0]["name"] == "Test Value 2"
    assert items[0]["expression"] == "5"


def test_measure_dicts_from_get_reply_contoso_data_shape():
    """Contoso fake Get still uses top-level data: [measure]."""
    items = measure_dicts_from_get_reply({
        "operation": "Get",
        "data": [{"name": "Total Sales", "tableName": "Sales", "expression": "SUM(X)", "formatString": "0"}],
    })
    assert items[0]["expression"] == "SUM(X)"


def test_measure_dicts_from_get_reply_empty_when_only_message():
    assert measure_dicts_from_get_reply({"message": "ok", "results": []}) == []
    assert measure_dicts_from_get_reply({"data": []}) == []


async def test_fetch_before_via_mcp_passes_connection_name_into_get():
    """Pre-change Get must pin the same connectionName the write args already carry (post-reconnect)."""
    seen: list[dict] = []

    class _Mcp:
        async def direct_call_tool(self, tool: str, args: dict):
            assert tool == "measure_operations"
            seen.append(args)
            return {"data": [{"expression": "SUM(Fact[X])", "formatString": "0"}]}

    before = await fetch_before_via_mcp(
        _Mcp(),
        "measure_operations",
        {
            "request": {
                "operation": "Update",
                "connectionName": "fresh-pin-after-reconnect",
                "definitions": [{
                    "tableName": "Fact",
                    "name": "Test Value 2",
                    "expression": "2",
                }],
            },
        },
    )
    assert before == [{
        "kind": "measure",
        "table": "Fact",
        "name": "Test Value 2",
        "expression": "SUM(Fact[X])",
        "formatString": "0",
    }]
    assert len(seen) == 1
    get_req = seen[0]["request"]
    assert get_req["operation"] == "Get"
    assert get_req["connectionName"] == "fresh-pin-after-reconnect"
    assert get_req["references"] == [{"tableName": "Fact", "name": "Test Value 2"}]


async def test_fetch_before_via_mcp_reads_microsoft_results_shape():
    """Approve path must not treat a successful Microsoft Get as measure-not-found."""

    class _Mcp:
        async def direct_call_tool(self, tool: str, args: dict):
            return {
                "operation": "Get",
                "message": "Processed 1 measure(s): 1 succeeded, 0 failed",
                "results": [{"data": {
                    "tableName": "Fact",
                    "name": "Test Value 2",
                    "expression": "5",
                    "formatString": "0",
                }}],
            }

    before = await fetch_before_via_mcp(
        _Mcp(),
        "measure_operations",
        {
            "request": {
                "operation": "Update",
                "connectionName": "PBIDesktop-Throwaway-1",
                "definitions": [{
                    "tableName": "Fact",
                    "name": "Test Value 2",
                    "expression": "6",
                }],
            },
        },
    )
    assert before == [{
        "kind": "measure",
        "table": "Fact",
        "name": "Test Value 2",
        "expression": "5",
        "formatString": "0",
    }]


async def test_fetch_before_via_mcp_omits_connection_name_when_write_had_none():
    seen: list[dict] = []

    class _Mcp:
        async def direct_call_tool(self, tool: str, args: dict):
            seen.append(args)
            return {"data": [{"expression": "1", "formatString": "0"}]}

    await fetch_before_via_mcp(
        _Mcp(),
        "measure_operations",
        {"request": {"operation": "Update",
                     "definitions": [{"tableName": "Sales", "name": "Total Sales", "expression": "2"}]}},
    )
    assert "connectionName" not in seen[0]["request"]


def test_snapshot_store_round_trip_and_wrong_file_key(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="file-a")
    record = store.take(
        tool="measure_operations",
        operation="create",
        args={"operation": "create", "name": "X", "table": "Sales"},
        before=[{"kind": "measure", "table": "Sales", "name": "X", "absent": True}],
        reverse_plan={"tool": "measure_operations", "args": {"operation": "delete", "name": "X"}},
        targets=[{"kind": "measure", "table": "Sales", "name": "X"}],
        call_id="c1",
    )
    assert store.get(record["change_id"], file_key="file-a")["call_id"] == "c1"
    assert store.get(record["change_id"], file_key="file-b") is None  # refuse other file


def test_snapshot_eviction_at_fifty_per_file(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f", max_per_file=MAX_SNAPSHOTS_PER_FILE)
    ids = []
    for i in range(MAX_SNAPSHOTS_PER_FILE + 5):
        rec = store.take(
            tool="measure_operations",
            operation="update",
            args={"operation": "update", "name": f"M{i}"},
            targets=[{"kind": "measure", "table": "Sales", "name": f"M{i}"}],
        )
        ids.append(rec["change_id"])
    remaining = {r["change_id"] for r in store.list("f") if r.get("kind") != "status"}
    # Oldest five should be gone from disk.
    for old in ids[:5]:
        assert store.get(old, file_key="f") is None
        assert old not in remaining
    assert store.get(ids[-1], file_key="f") is not None


def test_eviction_prefers_informational_undo_over_undoable_history(tmp_path):
    """Informational undo snapshots must not starve user-undoable records (B-11)."""
    store = SnapshotStore(root=tmp_path, file_key="f", max_per_file=3)
    first = store.take(
        tool="measure_operations", operation="update",
        args={"operation": "update", "name": "A"},
        targets=[{"kind": "measure", "table": "Sales", "name": "A"}],
        undoable=True, status="applied",
    )
    info = store.take(
        tool="measure_operations", operation="undo",
        args={"operation": "update", "name": "Z"},
        targets=[{"kind": "measure", "table": "Sales", "name": "Z"}],
        undoable=False, status="applied",
        reason="snapshot of an undo",
    )
    store.take(
        tool="measure_operations", operation="update",
        args={"operation": "update", "name": "B"},
        targets=[{"kind": "measure", "table": "Sales", "name": "B"}],
        undoable=True, status="applied",
    )
    # Fourth forces eviction: informational undo goes before the older undoable.
    store.take(
        tool="measure_operations", operation="update",
        args={"operation": "update", "name": "C"},
        targets=[{"kind": "measure", "table": "Sales", "name": "C"}],
        undoable=True, status="applied",
    )
    assert store.get(info["change_id"], file_key="f") is None
    assert store.get(first["change_id"], file_key="f") is not None


def test_eviction_never_removes_protected_change_id(tmp_path):
    store = SnapshotStore(root=tmp_path, file_key="f", max_per_file=2)
    a = store.take(tool="measure_operations", operation="update",
                   args={"operation": "update", "name": "A"},
                   targets=[{"kind": "measure", "table": "Sales", "name": "A"}])
    b = store.take(tool="measure_operations", operation="update",
                   args={"operation": "update", "name": "B"},
                   targets=[{"kind": "measure", "table": "Sales", "name": "B"}])
    store.protect(a["change_id"], b["change_id"])
    store.take(tool="measure_operations", operation="update",
               args={"operation": "update", "name": "C"},
               targets=[{"kind": "measure", "table": "Sales", "name": "C"}],
               protect={a["change_id"], b["change_id"]})
    # Both protected records survive even though we are over the cap.
    assert store.get(a["change_id"], file_key="f") is not None
    assert store.get(b["change_id"], file_key="f") is not None


async def test_failed_durable_snapshot_blocks_the_write(tmp_path):
    """Fail-closed still holds when a durable snapshot store is attached (T-30)."""
    turn = Turn(blocks=[tool_use("toolu_write", "measure_operations",
                                 {"operation": "update", "name": "Total Sales",
                                  "expression": "SUM(Sales[Net Amount])"})], stop_reason="tool_use")
    async with rig(tmp_path, turn, Turn(blocks=[text("Not applied.")]), mode="auto_approve") as r:
        r.gov.configure_store(tmp_path / "data", file_key="contoso")
        r.gov.snapshot_fails = True
        await r.run("Change Total Sales")
        assert r.writes() == []
        assert "snapshot failed" in r.gov.audit.reason_of("toolu_write")


async def test_successful_write_leaves_a_durable_snapshot(tmp_path):
    turn = Turn(blocks=[tool_use("toolu_write", "measure_operations",
                                 {"operation": "update", "name": "Total Sales",
                                  "expression": "SUM(Sales[Net Amount])"})], stop_reason="tool_use")
    async with rig(tmp_path, turn, Turn(blocks=[text("Updated.")]), mode="auto_approve") as r:
        r.gov.configure_store(tmp_path / "data", file_key="contoso")
        r.gov.injected_before = [{"kind": "measure", "table": "Sales", "name": "Total Sales",
                                  "expression": "SUM(Sales[Amount])"}]
        await r.run("Change Total Sales")
        assert len(r.writes()) == 1
        assert len(r.gov.snapshots) == 1
        change_id = r.gov.snapshots[0]["change_id"]
        loaded = r.gov.snapshot_store.get(change_id, file_key="contoso")
        assert loaded is not None
        assert loaded["undoable"] is True
        assert loaded["status"] == "applied"  # pending only until the write succeeds (B-09)
        assert loaded["reverse_plan"]["args"]["operation"] == "update"
        assert loaded["before"][0]["expression"] == "SUM(Sales[Amount])"


async def test_approval_path_still_snapshots_once(tmp_path):
    write = Turn(blocks=[tool_use("toolu_write", "measure_operations",
                                  {"operation": "update", "name": "Total Sales",
                                   "expression": "1"})], stop_reason="tool_use")
    async with rig(tmp_path, write, Turn(blocks=[text("Updated.")])) as r:
        r.gov.configure_store(tmp_path / "data")
        r.gov.injected_before = [{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}]
        first = await r.run("Change")
        approval = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write")})
        await r.run(message_history=first.messages, deferred_tool_results=approval)
        assert len(r.gov.snapshots) == 1
        assert r.gov.snapshots[0]["status"] == "applied"


async def test_tool_error_marks_snapshot_failed(tmp_path):
    """A raised MCP ToolError marks the pending snapshot failed (B-09)."""
    turn = Turn(blocks=[tool_use("toolu_bad", "measure_operations",
                                 {"operation": "update", "name": "Broken", "expression": "2"})],
                stop_reason="tool_use")
    async with rig(tmp_path, turn, Turn(blocks=[text("locked")]), mode="auto_approve") as r:
        r.gov.configure_store(tmp_path / "data", file_key="contoso")
        r.gov.injected_before = [{"kind": "measure", "table": "Sales", "name": "Broken",
                                  "expression": "1"}]
        await r.run("Change Broken")
        assert r.gov.audit.status_of("toolu_bad") == "failed"
        assert r.gov.snapshots[0]["status"] == "failed"
        refused = undo(
            r.gov.snapshots[0],
            changes=r.gov.snapshots,
            reader=type("R", (), {"get_measure": staticmethod(lambda t, n: {"expression": "1"})})(),
            executor=type("E", (), {"apply": staticmethod(lambda *a, **k: (_ for _ in ()).throw(AssertionError()))})(),
            file_key="contoso",
        )
        assert refused["ok"] is False
        assert "never landed" in refused["reason"]


def test_failed_overlapping_write_does_not_block_earlier_undo(tmp_path):
    """A later failed write on the same target must not block undoing the earlier success (B-09)."""
    store = SnapshotStore(root=tmp_path, file_key="f")
    targets = [{"kind": "measure", "table": "Sales", "name": "Total Sales"}]
    first = store.take(
        tool="measure_operations", operation="update",
        args={"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"},
        targets=targets, status="applied",
        before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "0"}],
        reverse_plan={"tool": "measure_operations",
                      "args": {"operation": "update", "name": "Total Sales", "table": "Sales",
                               "expression": "0"}},
    )
    failed = store.take(
        tool="measure_operations", operation="update",
        args={"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "2"},
        targets=targets, status="failed",
        before=[{"kind": "measure", "table": "Sales", "name": "Total Sales", "expression": "1"}],
        reverse_plan={"tool": "measure_operations",
                      "args": {"operation": "update", "name": "Total Sales", "table": "Sales",
                               "expression": "1"}},
    )
    assert newer_blocking(store.list("f"), first["change_id"]) is None
    assert undo(failed, changes=store.list("f"),
                reader=type("R", (), {"get_measure": staticmethod(lambda *a: {"expression": "1"})})(),
                executor=type("E", (), {"apply": staticmethod(lambda *a, **k: None)})(),
                file_key="f")["ok"] is False


async def test_timed_out_write_marked_failed(tmp_path):
    turn = Turn(blocks=[tool_use("toolu_slow", "measure_operations",
                                 {"operation": "update", "name": "Slow", "expression": "1"})],
                stop_reason="tool_use")
    async with rig(tmp_path, turn, Turn(blocks=[text("timed out")]), mode="auto_approve",
                   tool_timeout_s=0.3) as r:
        r.gov.configure_store(tmp_path / "data", file_key="contoso")
        r.gov.injected_before = [{"kind": "measure", "table": "Sales", "name": "Slow", "expression": "0"}]
        await r.run("Change Slow")
        assert r.gov.audit.status_of("toolu_slow") == "timeout"
        assert r.gov.snapshots[0]["status"] == "failed"
        assert r.writes() == []


async def test_error_payload_write_marked_failed_not_applied(tmp_path):
    """A non-raising MCP error payload must not leave the snapshot applied (Bugbot / B-09)."""
    gov = RigGovernance(mode="auto_approve")
    gov.configure_store(tmp_path / "data", file_key="contoso")

    class _Ctx:
        tool_call_id = "toolu_payload"
        tool_call_approved = True

    class _Wrapped:
        async def call_tool(self, name, tool_args, ctx, tool):
            return {"success": False, "message": "Update rejected by the model"}

        async def get_tools(self, ctx):
            return {}

        async def direct_call_tool(self, name, args):
            return {}

    toolset = GovernedToolset(wrapped=_Wrapped(), gov=gov)
    with pytest.raises(Exception) as raised:
        await toolset.call_tool(
            "measure_operations",
            {"operation": "update", "name": "Total Sales", "table": "Sales", "expression": "1"},
            _Ctx(),
            tool=None,  # type: ignore[arg-type]
        )
    assert "Update rejected" in str(raised.value)
    assert len(gov.snapshots) == 1
    assert gov.snapshots[0]["status"] == "failed"
    assert gov.audit.status_of("toolu_payload") == "failed"
    assert newer_blocking(
        [{"change_id": "earlier", "created_at": 1, "targets": gov.snapshots[0]["targets"],
          "status": "applied"},
         {**gov.snapshots[0], "created_at": 2}],
        "earlier",
    ) is None


async def test_concurrent_writes_keep_separate_before_state(tmp_path):
    """Overlapping writes must not cross-contaminate before blobs via a shared slot (B-08)."""
    gov = RigGovernance(mode="auto_approve")
    gov.configure_store(tmp_path / "data", file_key="contoso")
    barrier = asyncio.Event()
    entered = asyncio.Event()

    async def gated_fetch(mcp, tool_name, args):
        name = args.get("name") or ""
        if name == "Alpha":
            entered.set()
            await barrier.wait()
            return [{"kind": "measure", "table": "Sales", "name": "Alpha", "expression": "before-Alpha"}]
        await entered.wait()
        # Release the first call only after we have started the second fetch (interleave).
        barrier.set()
        return [{"kind": "measure", "table": "Sales", "name": "Beta", "expression": "before-Beta"}]

    class _Ctx:
        tool_call_id = "t"
        tool_call_approved = True

    class _Wrapped:
        async def call_tool(self, name, tool_args, ctx, tool):
            return {"ok": True}

        async def get_tools(self, ctx):
            return {}

        async def direct_call_tool(self, name, args):
            return {}

    # Production path must not assign the shared injected_before field.
    source = inspect.getsource(GovernedToolset.call_tool)
    assert "gov.injected_before =" not in source

    monkey = pytest.MonkeyPatch()
    monkey.setattr(checkpoint_mod, "fetch_before_via_mcp", gated_fetch)
    try:
        toolset = GovernedToolset(wrapped=_Wrapped(), gov=gov)

        async def one(call_id: str, name: str, expression: str):
            ctx = _Ctx()
            ctx.tool_call_id = call_id
            return await toolset.call_tool(
                "measure_operations",
                {"operation": "update", "name": name, "table": "Sales", "expression": expression},
                ctx,
                tool=None,  # type: ignore[arg-type]
            )

        await asyncio.gather(one("c-a", "Alpha", "1"), one("c-b", "Beta", "2"))
    finally:
        monkey.undo()

    by_name = {s["targets"][0]["name"]: s for s in gov.snapshots}
    assert by_name["Alpha"]["before"][0]["expression"] == "before-Alpha"
    assert by_name["Beta"]["before"][0]["expression"] == "before-Beta"
    assert by_name["Alpha"]["status"] == "applied"
    assert by_name["Beta"]["status"] == "applied"
    assert gov.injected_before is None
