"""Step 3: the app reads the model's names for the DAX editor itself, with metadata reads only (T-04).

These run metadata.py against core/rig/fake_real_mcp.py, a stand-in in Microsoft's request and reply shape (Linux
can't run the real server; promoted from this spike in T-29). Its log shows what actually reached the server.
Where the stand-in copies something step 3's first Windows run showed about the real server, its docstring says so.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from fastmcp.client.transports import StdioTransport
from pydantic_ai.mcp import MCPToolset

from shell import metadata as md

HERE = Path(__file__).resolve().parents[1]
FAKE_REAL_MCP = HERE.parent / "core" / "rig" / "fake_real_mcp.py"


def run_with_server(tmp_path: Path, body, **env: str):
    """Start the stand-in server, hand `body` a reader, and return (body's result, what reached the server)."""
    log = tmp_path / "server.jsonl"
    transport = StdioTransport(command=sys.executable, args=[str(FAKE_REAL_MCP)],
                               env={**os.environ, "FAKE_REAL_MCP_LOG": str(log), **env})

    async def main():
        toolset = MCPToolset(transport)
        async with toolset:
            reader = md.AppReader(call=lambda tool, args: toolset.direct_call_tool(tool, args))
            return await body(reader)

    result = asyncio.run(main())
    seen = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return result, seen


async def connected_catalog(reader, limit=md.LIST_LIMIT):
    await md.connect_to_desktop(reader, "Contoso Sales")
    return await md.read_catalog(reader, limit=limit)


def test_shell_app_reads_use_only_metadata_reads_on_the_pinned_connection(tmp_path):
    async def body(reader):
        found = await md.connect_to_desktop(reader, "Contoso Sales")
        return found, reader.pinned, await md.read_catalog(reader)

    (found, pinned, catalog), seen = run_with_server(tmp_path, body)
    assert found["found"] and pinned == "Contoso-Desktop-51234-1"
    assert catalog.counts() == {"tables": 5, "columns": 19, "measures": 4, "functions": 1}
    assert [s["operation"] for s in seen[:3]] == ["ListLocalInstances", "Connect", "ListConnections"]
    assert {s["operation"] for s in seen[3:]} == {"List"}  # only lists after connecting
    assert all(s["connectionName"] == pinned for s in seen[3:])  # every read after pinning names the app's connection
    per_table = sorted(s["tableNames"][0] for s in seen if s["tool"] == "column_operations")
    assert per_table == sorted(catalog.tables)  # each table's columns listed once, by name


@pytest.mark.parametrize("shape", ["grouped", "flat"])
def test_shell_columns_and_measures_keep_their_table(tmp_path, shape):
    # The real server groups column and measure lists by table (step 3's rerun); the first parser kept only the
    # largest group (B-05). A flat list with no table names is handled too.
    catalog, _ = run_with_server(tmp_path, connected_catalog, FAKE_REAL_MCP_SHAPE=shape)
    sales = [c["name"] for c in catalog.columns if c["table"] == "Sales"]
    assert sales == ["Amount", "Cost", "Quantity", "Order Date", "ProductKey", "StoreKey"]
    assert {m["table"] for m in catalog.measures} == {"Sales"} and len(catalog.measures) == 4
    assert catalog.columns_reported == len(catalog.columns)  # the tables' own column counts agree


def test_shell_refresh_sees_a_desktop_edit_only_after_reconnecting(tmp_path):
    # The stand-in copies what the rerun confirmed: answers come from a copy of the model taken at Connect (B-04).
    desktop = tmp_path / "desktop-edits.json"

    async def body(reader):
        before = await connected_catalog(reader)
        desktop.write_text(json.dumps({"Sales": ["Test Value"]}), encoding="utf-8")  # a measure added in Desktop
        same = await md.read_catalog(reader)
        found = await md.reconnect(reader, "Contoso Sales")
        return before, same, found, await md.read_catalog(reader)

    (before, same, found, fresh), seen = run_with_server(tmp_path, body, FAKE_REAL_MCP_DESKTOP_FILE=str(desktop))
    assert len(before.measures) == len(same.measures) == 4  # the same connection doesn't see the edit
    assert found["pinned"] and {"table": "Sales", "name": "Test Value"} in fresh.measures  # a new one does
    connection_calls = [s["operation"] for s in seen if s["tool"] == "connection_operations"]
    assert connection_calls[3:] == ["Disconnect", "ListLocalInstances", "Connect", "ListConnections"]  # closed, reopened


def test_shell_app_reads_refuse_anything_but_a_metadata_read(tmp_path):
    async def body(reader):
        await md.connect_to_desktop(reader, "Contoso Sales")
        with pytest.raises(md.RefusedRead):
            await reader.read("measure_operations", {"operation": "Delete", "references": []})
        with pytest.raises(md.RefusedRead):
            await reader.read("dax_query_operations", {"operation": "Execute", "query": "EVALUATE {1}"})
        return await reader.read("table_operations", {"operation": "List"})  # positive control: a read still runs

    listed, seen = run_with_server(tmp_path, body)
    assert [s["operation"] for s in seen[3:]] == ["List"]  # the refused calls never reached the server
    assert md.parse_items(listed)


def test_shell_catalog_keeps_names_only(tmp_path):
    async def body(reader):
        return await connected_catalog(reader), reader.log

    (catalog, log), _ = run_with_server(tmp_path, body)
    measure_read = next(e for e in log if e["tool"] == "measure_operations" and e["reply_keys"].get("items"))
    assert "expression" in measure_read["reply_keys"]["item_keys"]  # the server sent expressions...
    assert "made-up" not in json.dumps(catalog.for_page())  # ...and the page gets none of them


def test_shell_catalog_flags_a_list_that_came_back_full(tmp_path):
    catalog, _ = run_with_server(tmp_path, lambda reader: connected_catalog(reader, limit=10),
                                 FAKE_REAL_MCP_EXTRA_TABLES="3")  # 3 extra tables of 20 columns each
    assert catalog.full_pages.count("column_operations: one table's list") == 3
    assert not any(page.startswith("measure_operations") for page in catalog.full_pages)  # measures fit


def test_shell_reply_outlines_keep_shape_not_values():
    reply = {"operation": "List", "message": "2 columns", "data": [{"name": "Amount", "dataType": "Decimal"},
                                                                  {"name": "Cost", "dataType": "Decimal"}]}
    outline = md.outline_of(reply)
    assert outline == {"data": {"list_of": 2, "first": {"dataType": "str", "name": "str"}},
                       "message": "str", "operation": "str"}
    assert "Amount" not in json.dumps(outline)  # no values, only the shape
    keyed_by_name = {"data": {"Sales Fact": {"rows": 1}, "Date": {"rows": 2}}}
    assert md.outline_of(keyed_by_name) == {"data": {"keys_hidden": 2, "first": {"rows": "int"}}}  # keys hidden too


def test_shell_items_are_found_in_any_reply_shape():
    item = {"name": "Sales", "tableName": "Sales"}
    for reply in ({"operation": "List", "data": [item]}, [item], {"result": {"items": [item, {"other": 1}]}}):
        assert md.parse_items(json.dumps(reply)) == [item]
    assert md.parse_items("not JSON") == [] and md.parse_items(json.dumps({"data": []})) == []


def test_shell_editor_refresh_reads_twice_and_pushes_what_the_new_connection_sees(tmp_path, monkeypatch):
    # The editor's Refresh from model, end to end without a window: the path the first Windows run exercised.
    from shell.editor import EditorCore

    desktop = tmp_path / "desktop-edits.json"
    monkeypatch.setenv("FAKE_REAL_MCP_DESKTOP_FILE", str(desktop))
    core = EditorCore("fake", "Contoso Sales")
    core.start()
    try:
        assert core.outbox.after(0, wait_s=60), "the first names never arrived"
        desktop.write_text(json.dumps({"Sales": ["Test Value"]}), encoding="utf-8")  # a measure added in Desktop
        core.refresh()
        pushed = core.outbox.after(1, wait_s=60)
        assert pushed, "the refresh pushed nothing"
    finally:
        core.close()
    refresh = core.summary["refreshes"][0]
    assert refresh["same_connection"]["measures"] == 4 and refresh["after_reconnect"]["measures"] == 5
    assert refresh["pinned_again"]
    names = pushed[-1]["event"]["snapshot"]["modelCatalog"]["measures"]
    assert {"table": "Sales", "name": "Test Value"} in names  # the page gets the fresh names
