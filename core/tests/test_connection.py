"""T-25: reconnect policy on the connection holder (decision log row 54, B-04).

Offline only: Contoso fake in Microsoft's request shape. Proves the policy hooks, not live Desktop.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest
from fastmcp.client.transports import StdioTransport
from pydantic_ai.mcp import MCPToolset

from companion.powerbi.connection import (
    DEFAULT_RECONNECT_REASONS,
    ConnectionHolder,
    ReconnectFailed,
    connection_names,
    connection_string_for_hint,
    mcp_call,
)
from companion.powerbi.policy import PowerBIGovernance
from rig.fake_real_mcp import AUTOCONNECT_NAME, PORT

pytestmark = pytest.mark.anyio

FAKE = Path(__file__).resolve().parents[1] / "rig" / "fake_real_mcp.py"
CONTOSO_STRING = f"Data Source=localhost:{PORT}"


def _toolset(log: Path, *, desktop: Path | None = None, autoconnect: bool = True) -> MCPToolset:
    env = {**os.environ, "FAKE_REAL_MCP_LOG": str(log)}
    if autoconnect:
        env["FAKE_REAL_MCP_AUTOCONNECT"] = "1"
    if desktop is not None:
        env["FAKE_REAL_MCP_DESKTOP_FILE"] = str(desktop)
    return MCPToolset(StdioTransport(command=sys.executable, args=[str(FAKE)], env=env))


async def _measure_names(mcp: MCPToolset, table: str = "Sales") -> set[str]:
    result = await mcp.direct_call_tool(
        "measure_operations",
        {"request": {"operation": "List", "filter": {"tableNames": [table]}}},
    )
    data = (result or {}).get("data") if isinstance(result, dict) else None
    names: set[str] = set()
    if isinstance(data, list):
        for group in data:
            if isinstance(group, dict) and "measures" in group:
                for item in group["measures"] or []:
                    if isinstance(item, dict) and item.get("name"):
                        names.add(str(item["name"]))
            elif isinstance(group, dict) and group.get("name"):
                names.add(str(group["name"]))
    return names


def test_default_policy_covers_snapshot_undo_impact_only():
    assert DEFAULT_RECONNECT_REASONS == frozenset({"snapshot", "undo", "impact"})
    holder = ConnectionHolder(call=mcp_call(object()))  # call unused: policy only
    assert holder.requires_reconnect("snapshot")
    assert holder.requires_reconnect("undo")
    assert holder.requires_reconnect("impact")
    assert not holder.requires_reconnect("ai_turn")
    assert not holder.requires_reconnect("approval_card")
    assert not holder.requires_reconnect("desktop_signal")


def test_connection_string_for_hint_picks_matching_window():
    instances = [
        {"parentWindowTitle": "Other - Power BI Desktop", "connectionString": "Data Source=localhost:1"},
        {"parentWindowTitle": "Contoso Sales - Power BI Desktop", "port": 51234},
    ]
    string, seen = connection_string_for_hint(instances, "Contoso Sales")
    assert string == "Data Source=localhost:51234" and seen == 2
    by_port, _ = connection_string_for_hint([], "x", port=9)
    assert by_port == "Data Source=localhost:9"


async def test_ensure_fresh_skips_reasons_outside_the_policy(tmp_path):
    log = tmp_path / "pbi.jsonl"
    mcp = _toolset(log)
    async with mcp:
        holder = ConnectionHolder(call=mcp_call(mcp), connection_string=CONTOSO_STRING,
                                  pinned=AUTOCONNECT_NAME, file_hint="Contoso Sales")
        skipped = await holder.ensure_fresh("ai_turn")
        assert skipped["reconnected"] is False and skipped["skipped"] is True
        assert any(e.get("event") == "ensure_fresh_skipped" for e in holder.log)
        # Positive control: no Disconnect reached the fake for the skipped reason.
        if log.exists():
            seen = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
            assert not any(e.get("operation") == "Disconnect" for e in seen)
        else:
            assert holder.log  # holder recorded the skip even with an empty server log


async def test_ensure_fresh_reconnects_for_snapshot_and_sees_desktop_edit(tmp_path):
    desktop = tmp_path / "desktop.json"
    log = tmp_path / "pbi.jsonl"
    mcp = _toolset(log, desktop=desktop)
    gov = PowerBIGovernance(pinned_connection=AUTOCONNECT_NAME)
    async with mcp:
        holder = ConnectionHolder(
            call=mcp_call(mcp),
            connection_string=CONTOSO_STRING,
            pinned=AUTOCONNECT_NAME,
            file_hint="Contoso Sales",
            on_pinned=lambda name: setattr(gov, "pinned_connection", name),
        )
        gov.connection_holder = holder
        before = await _measure_names(mcp)
        desktop.write_text(json.dumps({"Sales": ["Desktop Only"]}), encoding="utf-8")
        same = await _measure_names(mcp)
        assert "Desktop Only" not in same and len(same) == len(before)

        fresh = await holder.ensure_fresh("snapshot")
        assert fresh["reconnected"] is True and fresh["pinned"]
        assert gov.pinned_connection == holder.pinned
        assert holder.pinned != AUTOCONNECT_NAME  # Connect assigned a new name
        after = await _measure_names(mcp)
        assert "Desktop Only" in after

        ops = [json.loads(line).get("operation") for line in log.read_text().splitlines() if line.strip()]
        # After the initial Lists: Disconnect → Connect → ListConnections (and the List that reads measures).
        assert "Disconnect" in ops and ops.count("Connect") >= 1


async def test_ensure_fresh_impact_and_undo_reasons_reconnect(tmp_path):
    log = tmp_path / "pbi.jsonl"
    mcp = _toolset(log)
    async with mcp:
        holder = ConnectionHolder(call=mcp_call(mcp), connection_string=CONTOSO_STRING,
                                  pinned=AUTOCONNECT_NAME, file_hint="Contoso Sales")
        for reason in ("undo", "impact"):
            result = await holder.ensure_fresh(reason)
            assert result["reconnected"] is True
            assert result["reason"] == reason
        assert [e["reason"] for e in holder.log if e.get("event") == "ensure_fresh"] == ["undo", "impact"]


async def test_checkpoint_snapshot_path_calls_ensure_fresh(tmp_path):
    """GovernedToolset reconnects before the pre-change snapshot when a holder is attached."""
    from companion.agent import make_agent
    from companion.endpoint import build_model
    from companion.governance import GovernanceHooks, GovernedToolset
    from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
    from rig.scenario import BASE_PROFILE

    create_args = {
        "request": {
            "operation": "Create",
            "definitions": [{
                "name": "T25 Probe",
                "tableName": "Sales",
                "expression": "1",
            }],
        },
    }
    turns = (
        Turn(blocks=[tool_use("toolu_t25", "measure_operations", create_args)], stop_reason="tool_use"),
        Turn(blocks=[text("Created.")]),
    )
    log = tmp_path / "pbi.jsonl"
    mcp = _toolset(log)
    gov = PowerBIGovernance(mode="auto_approve", pinned_connection=AUTOCONNECT_NAME)
    async with mcp:
        holder = ConnectionHolder(call=mcp_call(mcp), connection_string=CONTOSO_STRING,
                                  pinned=AUTOCONNECT_NAME, file_hint="Contoso Sales",
                                  on_pinned=lambda n: setattr(gov, "pinned_connection", n))
        gov.connection_holder = holder
        gov.configure_store(tmp_path / "data", file_key="contoso")
        wrapped = GovernedToolset(wrapped=mcp, gov=gov)
        with FakeAnthropic(*turns) as api:
            model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
            agent = make_agent(model, wrapped, settings, hooks=GovernanceHooks(gov=gov),
                               mode="auto_approve")
            async with agent:
                result = await agent.run("create a probe measure")
            assert result.output
        assert any(e.get("event") == "ensure_fresh" and e.get("reason") == "snapshot" for e in holder.log)
        assert gov.snapshots and gov.snapshots[0]["tool"] == "measure_operations"


async def test_session_undo_path_calls_ensure_fresh(tmp_path):
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.session import Session
    from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
    from rig.scenario import BASE_PROFILE

    create = {
        "request": {
            "operation": "Create",
            "definitions": [{
                "name": "Undo Fresh",
                "tableName": "Sales",
                "expression": "2",
            }],
        },
    }
    turns = (
        Turn(blocks=[text("Creating. "), tool_use("toolu_1", "measure_operations", create)],
             stop_reason="tool_use"),
        Turn(blocks=[text("Done.")]),
    )
    log = tmp_path / "pbi.jsonl"
    with FakeAnthropic(*turns) as api:
        gov = PowerBIGovernance(pinned_connection=AUTOCONNECT_NAME)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = _toolset(log)
        holder = ConnectionHolder(
            call=mcp_call(toolset),
            connection_string=CONTOSO_STRING,
            pinned=AUTOCONNECT_NAME,
            file_hint="Contoso Sales",
            on_pinned=lambda n: setattr(gov, "pinned_connection", n),
        )
        gov.connection_holder = holder
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso", mcp=toolset,
                          connection_holder=holder)
        session.start(wait_s=60)
        try:
            assert session.send("Create Undo Fresh") == {"ok": True}
            # Wait for approval card.
            import time
            deadline = time.time() + 30
            while time.time() < deadline and session.waiting is None:
                time.sleep(0.02)
            assert session.waiting is not None
            card = session.waiting
            assert session.respond(card["interrupt_id"], True, card["digest"]) == {"ok": True}
            assert session.idle.wait(30)
            change_id = session.gov.snapshots[0]["change_id"]
            holder.log.clear()  # isolate undo-path reconnects
            pin_before_undo = holder.pinned
            assert session.undo(change_id) == {"ok": True, "change_id": change_id}
            assert any(e.get("event") == "ensure_fresh" and e.get("reason") == "undo" for e in holder.log)
            # Drift Get after undo reconnect must pin the fresh connection, not omit the name.
            seen = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
            undo_gets = [e for e in seen if e.get("tool") == "measure_operations"
                         and str(e.get("operation") or "").lower() == "get"
                         and e.get("connectionName") == holder.pinned]
            assert undo_gets, f"undo Get must use pin {holder.pinned!r} (was {pin_before_undo!r})"
        finally:
            session.close()


def test_connection_names_helper():
    assert connection_names({"data": [{"connectionName": "A"}, {"connectionName": "B"}]}) == ["A", "B"]
    assert connection_names([{"connectionName": "Only"}]) == ["Only"]


def test_bind_args_rewrites_stale_connection_name():
    holder = ConnectionHolder(call=mcp_call(object()), pinned="fresh-pin")
    args = {"request": {"operation": "Create", "connectionName": "stale-pin",
                        "definitions": [{"name": "X", "tableName": "Sales", "expression": "1"}]}}
    bound = holder.bind_args(args)
    assert bound["request"]["connectionName"] == "fresh-pin"
    assert args["request"]["connectionName"] == "stale-pin"  # original untouched
    # Also pins when the call left the name out (app-owned connection).
    omitted = holder.bind_args({"request": {"operation": "Update", "definitions": []}})
    assert omitted["request"]["connectionName"] == "fresh-pin"


async def test_reconnect_fails_closed_when_connect_cannot_pin(tmp_path):
    """Disconnect clears the pin; a failed Connect must raise, not claim success (Bugbot)."""
    calls: list[tuple[str, str]] = []

    async def broken_call(tool: str, args: dict[str, Any]) -> Any:
        op = str((args.get("request") or {}).get("operation") or "")
        calls.append((tool, op))
        if op == "Disconnect":
            return {"operation": "Disconnect", "message": "ok", "data": None}
        if op == "Connect":
            return {"operation": "Connect", "message": "failed", "data": None}
        if op == "ListConnections":
            return {"operation": "ListConnections", "message": "0", "data": []}
        return {"operation": op, "message": "ok", "data": []}

    holder = ConnectionHolder(call=broken_call, connection_string=CONTOSO_STRING,
                              pinned="old-pin", file_hint="Contoso Sales")
    with pytest.raises(ReconnectFailed, match="no connection after Connect"):
        await holder.reconnect()
    assert holder.pinned is None  # previous session is gone; callers must refuse
    assert ("connection_operations", "Disconnect") in calls
    assert ("connection_operations", "Connect") in calls


async def test_ensure_fresh_propagates_reconnect_failure():
    async def broken_call(tool: str, args: dict[str, Any]) -> Any:
        op = str((args.get("request") or {}).get("operation") or "")
        if op == "Disconnect":
            return {"operation": "Disconnect", "data": None}
        if op == "Connect":
            return {"operation": "Connect", "data": None}
        if op == "ListConnections":
            return {"operation": "ListConnections", "data": []}
        return {"data": []}

    holder = ConnectionHolder(call=broken_call, connection_string=CONTOSO_STRING, pinned="old")
    with pytest.raises(ReconnectFailed):
        await holder.ensure_fresh("snapshot")


async def test_session_undo_refuses_when_reconnect_fails(tmp_path):
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.session import Session
    from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
    from rig.scenario import BASE_PROFILE

    create = {
        "request": {
            "operation": "Create",
            "definitions": [{"name": "Will Undo", "tableName": "Sales", "expression": "3"}],
        },
    }
    turns = (
        Turn(blocks=[text("Creating. "), tool_use("toolu_1", "measure_operations", create)],
             stop_reason="tool_use"),
        Turn(blocks=[text("Done.")]),
    )
    log = tmp_path / "pbi.jsonl"
    with FakeAnthropic(*turns) as api:
        gov = PowerBIGovernance(pinned_connection=AUTOCONNECT_NAME)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = _toolset(log)
        # Holder that reconnects successfully for the snapshot path, then breaks for undo.
        live = ConnectionHolder(
            call=mcp_call(toolset),
            connection_string=CONTOSO_STRING,
            pinned=AUTOCONNECT_NAME,
            file_hint="Contoso Sales",
            on_pinned=lambda n: setattr(gov, "pinned_connection", n),
        )
        gov.connection_holder = live
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso", mcp=toolset,
                          connection_holder=live)
        session.start(wait_s=60)
        try:
            assert session.send("Create Will Undo") == {"ok": True}
            import time
            deadline = time.time() + 30
            while time.time() < deadline and session.waiting is None:
                time.sleep(0.02)
            assert session.waiting is not None
            card = session.waiting
            assert session.respond(card["interrupt_id"], True, card["digest"]) == {"ok": True}
            assert session.idle.wait(30)
            change_id = session.gov.snapshots[0]["change_id"]

            async def broken_call(tool: str, args: dict[str, Any]) -> Any:
                op = str((args.get("request") or {}).get("operation") or "")
                if op == "Disconnect":
                    return {"operation": "Disconnect", "data": None}
                if op == "Connect":
                    return {"operation": "Connect", "data": None}
                if op == "ListConnections":
                    return {"operation": "ListConnections", "data": []}
                return {"data": []}

            live.call = broken_call
            refused = session.undo(change_id)
            assert refused["ok"] is False
            assert "reconnect failed" in refused["reason"]
        finally:
            session.close()


async def test_checkpoint_rebinds_connection_name_after_reconnect(tmp_path):
    """After ensure_fresh, the write args must carry the new pin, not the stale one (Bugbot)."""
    from companion.agent import make_agent
    from companion.endpoint import build_model
    from companion.governance import GovernanceHooks, GovernedToolset
    from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
    from rig.scenario import BASE_PROFILE

    # Approved-shaped call still names the autoconnect pin; after reconnect that name is dead.
    create_args = {
        "request": {
            "operation": "Create",
            "connectionName": AUTOCONNECT_NAME,
            "definitions": [{
                "name": "Rebound",
                "tableName": "Sales",
                "expression": "1",
            }],
        },
    }
    turns = (
        Turn(blocks=[tool_use("toolu_rebind", "measure_operations", create_args)], stop_reason="tool_use"),
        Turn(blocks=[text("Created.")]),
    )
    log = tmp_path / "pbi.jsonl"
    mcp = _toolset(log)
    gov = PowerBIGovernance(mode="auto_approve", pinned_connection=AUTOCONNECT_NAME)
    async with mcp:
        holder = ConnectionHolder(call=mcp_call(mcp), connection_string=CONTOSO_STRING,
                                  pinned=AUTOCONNECT_NAME, file_hint="Contoso Sales",
                                  on_pinned=lambda n: setattr(gov, "pinned_connection", n))
        gov.connection_holder = holder
        gov.configure_store(tmp_path / "data", file_key="contoso")
        wrapped = GovernedToolset(wrapped=mcp, gov=gov)
        with FakeAnthropic(*turns) as api:
            model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
            agent = make_agent(model, wrapped, settings, hooks=GovernanceHooks(gov=gov),
                               mode="auto_approve")
            async with agent:
                result = await agent.run("create Rebound")
            assert result.output
        assert holder.pinned != AUTOCONNECT_NAME
        # The durable snapshot (and thus the write) must record the new pin, not the stale name.
        snap_args = gov.snapshots[0]["args"]
        assert snap_args["request"]["connectionName"] == holder.pinned
        assert snap_args["request"]["connectionName"] != AUTOCONNECT_NAME
        # Server log: Create must have used the fresh connection name.
        seen = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
        creates = [e for e in seen if e.get("tool") == "measure_operations"
                   and str(e.get("operation") or "").lower() == "create"]
        assert creates and creates[0].get("connectionName") == holder.pinned


async def test_checkpoint_prechange_get_uses_fresh_connection_name(tmp_path):
    """Update path: post-reconnect pre-change Get must name the new pin (Windows empty-Get bug)."""
    from companion.agent import make_agent
    from companion.endpoint import build_model
    from companion.governance import GovernanceHooks, GovernedToolset
    from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
    from rig.scenario import BASE_PROFILE

    update_args = {
        "request": {
            "operation": "Update",
            "connectionName": AUTOCONNECT_NAME,
            "definitions": [{
                "name": "Total Sales",
                "tableName": "Sales",
                "expression": "SUM(Sales[Amount]) + 0",
            }],
        },
    }
    turns = (
        Turn(blocks=[tool_use("toolu_getpin", "measure_operations", update_args)], stop_reason="tool_use"),
        Turn(blocks=[text("Updated.")]),
    )
    log = tmp_path / "pbi.jsonl"
    mcp = _toolset(log)
    gov = PowerBIGovernance(mode="auto_approve", pinned_connection=AUTOCONNECT_NAME)
    async with mcp:
        holder = ConnectionHolder(call=mcp_call(mcp), connection_string=CONTOSO_STRING,
                                  pinned=AUTOCONNECT_NAME, file_hint="Contoso Sales",
                                  on_pinned=lambda n: setattr(gov, "pinned_connection", n))
        gov.connection_holder = holder
        gov.configure_store(tmp_path / "data", file_key="contoso")
        wrapped = GovernedToolset(wrapped=mcp, gov=gov)
        with FakeAnthropic(*turns) as api:
            model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
            agent = make_agent(model, wrapped, settings, hooks=GovernanceHooks(gov=gov),
                               mode="auto_approve")
            async with agent:
                result = await agent.run("update Total Sales")
            assert result.output
        assert holder.pinned != AUTOCONNECT_NAME
        assert gov.snapshots and gov.snapshots[0]["status"] == "applied"
        seen = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
        gets = [e for e in seen if e.get("tool") == "measure_operations"
                and str(e.get("operation") or "").lower() == "get"]
        assert gets, "pre-change Get must reach the server"
        assert gets[0].get("connectionName") == holder.pinned
        updates = [e for e in seen if e.get("tool") == "measure_operations"
                   and str(e.get("operation") or "").lower() == "update"]
        assert updates and updates[0].get("connectionName") == holder.pinned


def test_session_connects_on_start_when_holder_has_no_pin(tmp_path):
    """Product real-MCP path: Session Connects once the child process is up (row 28). Offline Contoso."""
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.session import Session
    from rig.fake_anthropic import FakeAnthropic
    from rig.scenario import BASE_PROFILE

    log = tmp_path / "pbi.jsonl"
    with FakeAnthropic() as api:
        gov = PowerBIGovernance(pinned_connection=None)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = _toolset(log, autoconnect=False)
        holder = ConnectionHolder(
            call=mcp_call(toolset),
            connection_string=CONTOSO_STRING,
            pinned=None,
            file_hint="Contoso Sales",
            on_pinned=lambda n: setattr(gov, "pinned_connection", n),
        )
        gov.connection_holder = holder
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso", mcp=toolset,
                          connection_holder=holder)
        session.start(wait_s=60)
        try:
            assert holder.pinned is not None
            assert gov.pinned_connection == holder.pinned
            assert any(e.get("event") == "connect" for e in holder.log)
            seen = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
            assert any(str(e.get("operation") or "").lower() == "connect" for e in seen)
        finally:
            session.close()


def test_session_skips_connect_on_start_when_already_pinned(tmp_path):
    """Contoso fake / pre-pinned path: no second Connect at Session start."""
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.session import Session
    from rig.fake_anthropic import FakeAnthropic
    from rig.scenario import BASE_PROFILE

    log = tmp_path / "pbi.jsonl"
    with FakeAnthropic() as api:
        gov = PowerBIGovernance(pinned_connection=AUTOCONNECT_NAME)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = _toolset(log, autoconnect=True)
        holder = ConnectionHolder(
            call=mcp_call(toolset),
            connection_string=CONTOSO_STRING,
            pinned=AUTOCONNECT_NAME,
            file_hint="Contoso Sales",
            on_pinned=lambda n: setattr(gov, "pinned_connection", n),
        )
        gov.connection_holder = holder
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso", mcp=toolset,
                          connection_holder=holder)
        session.start(wait_s=60)
        try:
            assert holder.pinned == AUTOCONNECT_NAME
            assert not any(e.get("event") == "connect" for e in holder.log)
        finally:
            session.close()


def test_session_connect_miss_keeps_mcp_alive_and_retries_on_send(tmp_path):
    """Bugbot: Connect miss must not tear down MCP; send retries after Desktop becomes findable."""
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.session import Session
    from rig.fake_anthropic import FakeAnthropic, Turn, text
    from rig.scenario import BASE_PROFILE

    log = tmp_path / "pbi.jsonl"
    # No connection_string + unmatched hint → ListLocalInstances finds nothing.
    with FakeAnthropic(Turn(blocks=[text("Hello.")])) as api:
        gov = PowerBIGovernance(pinned_connection=None)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = _toolset(log, autoconnect=False)
        holder = ConnectionHolder(
            call=mcp_call(toolset),
            connection_string=None,
            pinned=None,
            file_hint="Missing Model",
            on_pinned=lambda n: setattr(gov, "pinned_connection", n),
        )
        gov.connection_holder = holder
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso", mcp=toolset,
                          connection_holder=holder)
        session.start(wait_s=60)
        try:
            assert session._start_error is None  # MCP stayed up
            assert holder.pinned is None
            assert session._connect_error and "Missing Model" in session._connect_error
            # Connect miss must not emit RUN_ERROR (page would clear composer busy — Bugbot).
            assert not any(i["event"].get("type") == "RUN_ERROR" for i in session.outbox.after(0))
            refused = session.send("hi")
            assert refused["ok"] is False and "Missing Model" in refused["reason"]
            assert not any(i["event"].get("type") == "RUN_ERROR" for i in session.outbox.after(0))
            # Desktop "opened": point at Contoso and retry — Connect must succeed without restart.
            holder.file_hint = "Contoso Sales"
            holder.connection_string = CONTOSO_STRING
            assert session.send("hi") == {"ok": True}
            assert holder.pinned is not None
            assert session._connect_error is None
            assert session.idle.wait(30)
        finally:
            session.close()


def test_session_send_refuses_when_connect_raises(tmp_path):
    """Bugbot: Connect exceptions must become a plain send refusal, not escape to the page."""
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.session import Session
    from rig.fake_anthropic import FakeAnthropic
    from rig.scenario import BASE_PROFILE

    log = tmp_path / "pbi.jsonl"
    with FakeAnthropic() as api:
        gov = PowerBIGovernance(pinned_connection=None)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = _toolset(log, autoconnect=False)

        async def boom(tool: str, args: dict[str, Any]) -> Any:
            raise RuntimeError("MCP connect blew up")

        holder = ConnectionHolder(
            call=boom,
            connection_string=CONTOSO_STRING,
            pinned=None,
            file_hint="Contoso Sales",
            on_pinned=lambda n: setattr(gov, "pinned_connection", n),
        )
        gov.connection_holder = holder
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso", mcp=toolset,
                          connection_holder=holder)
        session.start(wait_s=60)
        try:
            assert session._start_error is None
            refused = session.send("hi")
            assert refused["ok"] is False
            assert "could not connect" in refused["reason"]
            assert "MCP connect blew up" in refused["reason"]
        finally:
            session.close()
