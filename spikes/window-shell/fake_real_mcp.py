"""A stand-in for Microsoft's Power BI Modeling MCP server, in its request and reply shape, for step 3's offline
checks (T-04). Linux can't run the real one (decision log row 22).

Like the real server, every tool takes one `request` object with an `operation`, and replies
{"operation", "message", "data"}. It holds a made-up Contoso model and answers only what step 3 needs: finding,
connecting to and disconnecting from the "Desktop" model, and listing tables, columns, measures and functions.

What it copies from the real server, as step 3's Windows runs saw it (2026-11-28; key names from the reports):
- ListLocalInstances and ListConnections items carry the real keys (connectionString, parentWindowTitle, port...;
  connectionName, connectedAt, databaseName...).
- Table items carry columnCount and measureCount. Column and measure lists come grouped by table:
  data: [{"tableName", "columns": [...]}]. FAKE_REAL_MCP_SHAPE=flat gives one flat list with no table names instead.
- Lists stop at filter.maxResults, 200 by default, as the real server's schema says.
- Answers come from a copy of the model taken at Connect: confirmed by the rerun, where the same connection still
  read 16 measures after you added one in Desktop, and a reconnect read 17. Measures added to the
  FAKE_REAL_MCP_DESKTOP_FILE (JSON, table -> measure names) stand in for such edits.

Every request is appended to the JSON-lines file in FAKE_REAL_MCP_LOG. FAKE_REAL_MCP_EXTRA_TABLES adds that
many made-up tables of 20 columns and 2 measures each, for scale checks.
"""

from __future__ import annotations

import copy
import json
import os
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

LOG = os.environ.get("FAKE_REAL_MCP_LOG")
DESKTOP_FILE = os.environ.get("FAKE_REAL_MCP_DESKTOP_FILE")  # edits "made in Desktop" after the app connected
SHAPE = os.environ.get("FAKE_REAL_MCP_SHAPE", "grouped")
PORT = 51234
COLUMNS = {
    "Sales": [("Amount", "Decimal"), ("Cost", "Decimal"), ("Quantity", "Int64"), ("Order Date", "DateTime"),
              ("ProductKey", "Int64"), ("StoreKey", "Int64")],
    "Product": [("Product", "String"), ("Category", "String"), ("Subcategory", "String"), ("ProductKey", "Int64")],
    "Store": [("Store", "String"), ("Region", "String"), ("StoreKey", "Int64")],
    "Customer": [("Customer", "String"), ("City", "String")],
    "Date": [("Date", "DateTime"), ("Year", "Int64"), ("Month", "String"), ("Fiscal Quarter", "String")],
}
MEASURES = {"Sales": ["Total Sales", "Gross Margin", "Margin %", "Returns"]}
FUNCTIONS = ["ContosoDiscount"]
for index in range(int(os.environ.get("FAKE_REAL_MCP_EXTRA_TABLES", "0") or 0)):
    table = f"Contoso Table {index + 1:03d}"
    COLUMNS[table] = [(f"Column {n:02d}", "String") for n in range(1, 21)]
    MEASURES[table] = [f"Measure {table[-3:]} A", f"Measure {table[-3:]} B"]

server = MCPServer(name="fake-powerbi-modeling-real-shape")
state: dict[str, Any] = {"connections": 0, "connection": None, "snapshot": None}


def _engine() -> dict[str, Any]:
    """The model as the Desktop engine has it now: the built-in tables, plus any edits "made in Desktop"."""
    measures = copy.deepcopy(MEASURES)
    if DESKTOP_FILE and os.path.exists(DESKTOP_FILE):
        with open(DESKTOP_FILE, encoding="utf-8") as handle:
            for table, names in json.load(handle).items():
                measures.setdefault(table, []).extend(names)
    return {"columns": copy.deepcopy(COLUMNS), "measures": measures}


def _log(tool: str, request: dict[str, Any]) -> None:
    if LOG:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"tool": tool, "operation": request.get("operation"),
                                     "connectionName": request.get("connectionName"),
                                     "tableNames": (request.get("filter") or {}).get("tableNames")}) + "\n")


def _reply(operation: str, data: Any, what: str = "items") -> dict[str, Any]:
    count = len(data) if isinstance(data, list) else 1
    return {"operation": operation, "message": f"{count} {what}", "data": data}


def _operation(request: dict[str, Any]) -> str:
    return str(request.get("operation") or "").lower()


def _snapshot() -> dict[str, Any]:
    if state["snapshot"] is None:
        raise ToolError("Not connected. Use connection_operations Connect first.")
    return state["snapshot"]


def _list(request: dict[str, Any], items_by_table: dict[str, list[dict[str, Any]]], what: str) -> dict[str, Any]:
    flt = request.get("filter") if isinstance(request.get("filter"), dict) else {}
    wanted = flt.get("tableNames")
    limit = int(flt.get("maxResults") or 200)
    tables = [t for t in items_by_table if not wanted or t in wanted]
    if SHAPE == "flat":
        return _reply("List", [item for t in tables for item in items_by_table[t]][:limit], what)
    return _reply("List", [{"tableName": t, what: items_by_table[t][:limit]} for t in tables], what)


@server.tool(description="Connections: ListLocalInstances, Connect, Disconnect, ListConnections.")
def connection_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("connection_operations", request)
    op = _operation(request)
    if op == "listlocalinstances":
        return _reply("ListLocalInstances", [{"connectionString": f"Data Source=localhost:{PORT}",
                                              "parentProcessName": "PBIDesktop", "port": PORT, "processId": 4242,
                                              "parentWindowTitle": "Contoso Sales - Power BI Desktop",
                                              "startTime": "2026-11-28T09:00:00"}])
    if op == "connect":
        state["connections"] += 1
        state["connection"] = f"Contoso-Desktop-{PORT}-{state['connections']}"
        state["snapshot"] = _engine()  # the server's own copy, taken now
        return {"operation": "Connect", "message": "Connected", "data": {"dataSource": f"localhost:{PORT}"}}
    if op == "disconnect":
        state["connection"], state["snapshot"] = None, None
        return {"operation": "Disconnect", "message": "Disconnected", "data": None}
    if op == "listconnections":
        names = [state["connection"]] if state["connection"] else []
        return _reply("ListConnections", [{"connectionName": n, "serverName": f"localhost:{PORT}",
                                           "databaseName": "made-up", "connectedAt": "2026-11-28T09:00:00",
                                           "hasTrace": False, "hasTransaction": False, "isCloudConnection": False,
                                           "isOffline": False, "sessionId": "made-up"} for n in names])
    raise ToolError(f"Unsupported operation: {request.get('operation')}")


@server.tool(description="Tables: List.")
def table_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("table_operations", request)
    if _operation(request) != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    snap = _snapshot()
    return _reply("List", [{"name": t, "columnCount": len(cols), "measureCount": len(snap["measures"].get(t, [])),
                            "partitionCount": 1, "storageMode": "Import"} for t, cols in snap["columns"].items()],
                  "tables")


@server.tool(description="Columns: List, with filter.tableNames and filter.maxResults (default 200).")
def column_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("column_operations", request)
    if _operation(request) != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    snap = _snapshot()
    return _list(request, {t: [{"name": c, "dataType": d, "formatString": "", "summarizeBy": "None"} for c, d in cols]
                           for t, cols in snap["columns"].items()}, "columns")


@server.tool(description="Measures: List, with filter.tableNames and filter.maxResults (default 200).")
def measure_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("measure_operations", request)
    if _operation(request) != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    snap = _snapshot()
    by_table = {t: [{"name": m, "formatString": "0", "expression": "made-up"} for m in names]
                for t, names in snap["measures"].items()}
    return _list(request, {t: by_table.get(t, []) for t in snap["columns"]}, "measures")


@server.tool(description="Model functions: List.")
def function_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("function_operations", request)
    if _operation(request) != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    _snapshot()
    return _reply("List", [{"name": name, "expression": "made-up"} for name in FUNCTIONS], "functions")


if __name__ == "__main__":
    server.run()  # stdio, like Microsoft's server
