"""Step 3: the app reads the model's names for the DAX editor itself, with metadata reads only (T-04).

These run metadata.py against fake_real_mcp.py, a stand-in in Microsoft's request and reply shape (Linux can't run
the real server). Its log shows what actually reached the server.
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

import metadata as md

HERE = Path(__file__).resolve().parent.parent


def run_with_server(tmp_path: Path, body, **env: str):
    """Start the stand-in server, hand `body` a reader, and return (body's result, what reached the server)."""
    log = tmp_path / "server.jsonl"
    transport = StdioTransport(command=sys.executable, args=[str(HERE / "fake_real_mcp.py")],
                               env={**os.environ, "FAKE_REAL_MCP_LOG": str(log), **env})

    async def main():
        toolset = MCPToolset(transport)
        async with toolset:
            reader = md.AppReader(call=lambda tool, args: toolset.direct_call_tool(tool, args))
            return await body(reader)

    result = asyncio.run(main())
    seen = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return result, seen


def test_app_reads_use_only_metadata_reads_on_the_pinned_connection(tmp_path):
    async def body(reader):
        found = await md.connect_to_desktop(reader, "Contoso Sales")
        return found, reader.pinned, await md.read_catalog(reader)

    (found, pinned, catalog), seen = run_with_server(tmp_path, body)
    assert found["found"] and pinned == "Contoso-Desktop-51234"
    assert catalog.counts() == {"tables": 5, "columns": 19, "measures": 4, "functions": 1}
    assert [s["operation"] for s in seen] == ["ListLocalInstances", "Connect", "ListConnections",
                                              "List", "List", "List", "List"]
    assert all(s["connectionName"] == pinned for s in seen[3:])  # every read after pinning names the app's connection


def test_app_reads_refuse_anything_but_a_metadata_read(tmp_path):
    async def body(reader):
        with pytest.raises(md.RefusedRead):
            await reader.read("measure_operations", {"operation": "Delete", "references": []})
        with pytest.raises(md.RefusedRead):
            await reader.read("dax_query_operations", {"operation": "Execute", "query": "EVALUATE {1}"})
        return await reader.read("table_operations", {"operation": "List"})  # positive control: a read still runs

    listed, seen = run_with_server(tmp_path, body)
    assert [s["operation"] for s in seen] == ["List"]  # the refused calls never reached the server
    assert md.parse_items(listed)


def test_catalog_keeps_names_only(tmp_path):
    async def body(reader):
        await md.connect_to_desktop(reader, "Contoso Sales")
        return await md.read_catalog(reader), reader.log

    (catalog, log), _ = run_with_server(tmp_path, body)
    measure_read = next(entry for entry in log if entry["tool"] == "measure_operations")
    assert "expression" in measure_read["reply_keys"]["item_keys"]  # the server sent expressions...
    assert "made-up" not in json.dumps(catalog.for_page())  # ...and the page gets none of them


def test_catalog_flags_a_list_that_came_back_full(tmp_path):
    async def body(reader):
        await md.connect_to_desktop(reader, "Contoso Sales")
        return await md.read_catalog(reader, limit=50)

    catalog, _ = run_with_server(tmp_path, body, FAKE_REAL_MCP_EXTRA_TABLES="10")  # 219 columns in all
    assert catalog.counts()["columns"] == 50 and "column_operations" in catalog.full_pages
    assert "measure_operations" not in catalog.full_pages  # 24 measures fit: only a full list is flagged


def test_items_are_found_in_any_reply_shape():
    item = {"name": "Sales", "tableName": "Sales"}
    for reply in ({"operation": "List", "data": [item]}, [item], {"result": {"items": [item, {"other": 1}]}}):
        assert md.parse_items(json.dumps(reply)) == [item]
    assert md.parse_items("not JSON") == [] and md.parse_items(json.dumps({"data": []})) == []
