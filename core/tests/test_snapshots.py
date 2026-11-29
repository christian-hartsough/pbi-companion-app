"""T-30 slice B: durable snapshot store, eviction, fail-closed writes."""

from __future__ import annotations

import pytest
from pydantic_ai import DeferredToolResults

from companion.governance.snapshots import MAX_SNAPSHOTS_PER_FILE, SnapshotStore
from rig.fake_anthropic import Turn, text, tool_use
from rig.scenario import rig

pytestmark = pytest.mark.anyio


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
