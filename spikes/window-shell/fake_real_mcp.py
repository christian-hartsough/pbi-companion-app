"""A stand-in for Microsoft's Power BI Modeling MCP server, in its request and reply shape, for step 3's offline
checks (T-04). Linux can't run the real one (decision log row 22).

Like the real server, every tool takes one `request` object with an `operation`, and replies
{"operation", "message", "data"}. It holds a made-up Contoso model and answers only what step 3 needs: finding
and connecting to the "Desktop" model, and listing tables, columns, measures and functions. Lists stop at
`filter.maxResults`, 200 by default, as the real server's schema says. Anything else is an error.

Every request is appended to the JSON-lines file in FAKE_REAL_MCP_LOG, so tests can prove what reached the server.
FAKE_REAL_MCP_EXTRA_TABLES adds that many made-up tables of 20 columns and 2 measures each, for scale checks.
"""

from __future__ import annotations

import json
import os
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

LOG = os.environ.get("FAKE_REAL_MCP_LOG")
PORT = 51234
CONNECTION = f"Contoso-Desktop-{PORT}"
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


def _log(tool: str, request: dict[str, Any]) -> None:
    if LOG:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"tool": tool, "operation": request.get("operation"),
                                     "connectionName": request.get("connectionName")}) + "\n")


def _reply(operation: str, data: Any, what: str = "items") -> dict[str, Any]:
    count = len(data) if isinstance(data, list) else 1
    return {"operation": operation, "message": f"{count} {what}", "data": data}


def _limited(items: list[dict[str, Any]], request: dict[str, Any]) -> list[dict[str, Any]]:
    flt = request.get("filter") if isinstance(request.get("filter"), dict) else {}
    tables = flt.get("tableNames")
    if tables:
        items = [i for i in items if i["tableName"] in tables]
    return items[: int(flt.get("maxResults") or 200)]


def _operation(request: dict[str, Any]) -> str:
    return str(request.get("operation") or "")


@server.tool(description="Connections: ListLocalInstances, Connect, ListConnections.")
def connection_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("connection_operations", request)
    op = _operation(request).lower()
    if op == "listlocalinstances":
        return _reply("ListLocalInstances", [{"processId": 4242, "port": PORT, "dataSource": f"localhost:{PORT}",
                                              "fileName": "Contoso Sales", "title": "Contoso Sales - Power BI Desktop"}])
    if op == "connect":
        return {"operation": "Connect", "message": "Connected", "data": {"dataSource": f"localhost:{PORT}"}}
    if op == "listconnections":
        return _reply("ListConnections", [{"connectionName": CONNECTION, "dataSource": f"localhost:{PORT}"}])
    raise ToolError(f"Unsupported operation: {request.get('operation')}")


@server.tool(description="Tables: List.")
def table_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("table_operations", request)
    if _operation(request).lower() != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    return _reply("List", [{"name": table, "isHidden": False} for table in COLUMNS], "tables")


@server.tool(description="Columns: List, with filter.tableNames and filter.maxResults (default 200).")
def column_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("column_operations", request)
    if _operation(request).lower() != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    items = [{"tableName": t, "name": c, "dataType": d} for t, cols in COLUMNS.items() for c, d in cols]
    return _reply("List", _limited(items, request), "columns")


@server.tool(description="Measures: List, with filter.tableNames and filter.maxResults (default 200).")
def measure_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("measure_operations", request)
    if _operation(request).lower() != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    items = [{"tableName": t, "name": m, "expression": "made-up", "description": "made-up"}
             for t, names in MEASURES.items() for m in names]
    return _reply("List", _limited(items, request), "measures")


@server.tool(description="Model functions: List.")
def function_operations(request: dict[str, Any]) -> dict[str, Any]:
    _log("function_operations", request)
    if _operation(request).lower() != "list":
        raise ToolError(f"Unsupported operation: {request.get('operation')}")
    return _reply("List", [{"name": name, "expression": "made-up"} for name in FUNCTIONS], "functions")


if __name__ == "__main__":
    server.run()  # stdio, like Microsoft's server
