"""T-04, step 3: the model's names for the DAX editor's autocomplete, read by the app itself, not by the AI.

The app picks the Desktop model and connects to it (decision log row 28), then lists tables, columns, measures
and the model's own DAX functions. Every call is checked against the real server's operation classes first
(companion/powerbi/policy.py): anything but a metadata read is refused before it reaches the server. The server also
runs with --readonly, as a second layer.

Microsoft's server replies {"operation", "message", "data"} (T-15 step 2). Step 3's first Windows run (2026-11-28)
showed two things the design now handles:
- Column and measure items carry no table name (their keys: name, dataType, formatString and the like). So the
  app lists columns and measures one table at a time, with filter.tableNames, and takes the table from the request.
- Eight refreshes all returned the same 15 measures after a measure was added in Desktop. The likely cause is that
  the server answers from its own copy of the model, taken when it connected. So a refresh reads once on the
  same connection, then reconnects and reads again, and records both counts. The next run shows which was right.
The parsers accept any JSON that holds named items. The log records each reply's outline, with keys and list
lengths but no values, so the report shows the real shape without any names from the model.

The catalog sent to the page holds names, tables and data types only. Expressions and descriptions stay here.
"""

from __future__ import annotations

import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"  # the real-server policy
PROBES = HERE.parent / "spikes" / "pydantic-ai-limits" / "windows"  # T-15's connection helpers
for folder in (CORE, PROBES):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from companion.powerbi.policy import READ, classify  # noqa: E402

# Lists default to 200 items on Microsoft's server ("maxResults ... Default: 200", its tool schema, 1.0.1).
LIST_LIMIT = 5000
Call = Callable[[str, dict[str, Any]], Awaitable[Any]]


class RefusedRead(Exception):
    """The app asked for something other than a metadata read."""


def text_of(value: Any) -> str:
    """The text of a tool result, whatever its form."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, (list, tuple)):
        return "\n".join(text_of(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, default=str)
    for attr in ("content", "data", "text", "resource"):
        if hasattr(value, attr):
            return text_of(getattr(value, attr))
    return str(value)


@dataclass
class AppReader:
    """The app's own calls to the server: metadata reads only, always on the connection the app opened."""

    call: Call
    pinned: str | None = None
    log: list[dict[str, Any]] = field(default_factory=list)  # tool, operation, ok, ms, reply keys: no values
    outlines: dict[str, Any] = field(default_factory=dict)   # the first reply of each kind of call, without values

    async def read(self, tool: str, request: dict[str, Any]) -> str:
        request = dict(request)
        if self.pinned and "connectionName" not in request:
            request["connectionName"] = self.pinned
        args = {"request": request}
        if classify(tool, args) != READ:
            self.log.append({"tool": tool, "operation": request.get("operation"), "ok": False, "refused": True})
            raise RefusedRead(f"{tool} {request.get('operation')!r} is not a metadata read")
        started = time.perf_counter()
        try:
            text = text_of(await self.call(tool, args))
        except Exception as error:
            self.log.append({"tool": tool, "operation": request.get("operation"), "ok": False,
                             "error": f"{type(error).__name__}: {error}"[:200]})
            raise
        self.log.append({"tool": tool, "operation": request.get("operation"), "ok": True,
                         "ms": round((time.perf_counter() - started) * 1000, 1), "reply_keys": keys_of(text)})
        filtered = bool((request.get("filter") or {}).get("tableNames"))
        kind = f"{tool} {request.get('operation')}" + (" (one table)" if filtered else "")
        if kind not in self.outlines:
            try:
                self.outlines[kind] = outline_of(json.loads(text))
            except (TypeError, ValueError):
                self.outlines[kind] = {"text_chars": len(text)}
        return text


def keys_of(text: str) -> dict[str, Any]:
    """A reply's structure without its values: top-level keys, and the keys of the first item in its data."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return {"text_chars": len(text)}
    out: dict[str, Any] = {"top": sorted(data) if isinstance(data, dict) else type(data).__name__}
    items = items_in(data)
    if items:
        out["item_keys"] = sorted(items[0])
        out["items"] = len(items)
    return out


FIELD_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,40}$")


def outline_of(value: Any, depth: int = 0) -> Any:
    """A reply's shape with no values: dict keys, list lengths, and the type of each leaf.

    Keys are kept only when they look like field names. A dict keyed by something else (a model's table names,
    say) is summarized by its size, so no name from the model can reach the report through a key.
    """
    if depth > 5:
        return "..."
    if isinstance(value, dict):
        if len(value) > 30 or not all(FIELD_NAME.match(str(k)) for k in value):
            first = next(iter(value.values()), None)
            return {"keys_hidden": len(value), "first": outline_of(first, depth + 1) if value else None}
        return {str(k): outline_of(v, depth + 1) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return {"list_of": len(value), "first": outline_of(value[0], depth + 1) if value else None}
    return type(value).__name__


def items_in(data: Any) -> list[dict[str, Any]]:
    """The named items in a reply: the largest list of dicts that have a name, wherever it sits."""
    best: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        nonlocal best
        if isinstance(value, list):
            named = [v for v in value if isinstance(v, dict) and isinstance(name_of(v), str)]
            if len(named) > len(best):
                best = named
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    walk(data)
    return best


def name_of(item: dict[str, Any]) -> Any:
    """An item's name, whatever the key's case."""
    for key in ("name", "Name"):
        if key in item:
            return item[key]
    return None


def field_of(item: dict[str, Any], *names: str) -> Any:
    lowered = {str(k).lower(): v for k, v in item.items()}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None


def parse_items(text: str) -> list[dict[str, Any]]:
    try:
        return items_in(json.loads(text))
    except (TypeError, ValueError):
        return []


@dataclass
class Catalog:
    """What the editor's autocomplete needs: names only, plus each column's and measure's table."""

    tables: list[str] = field(default_factory=list)
    columns: list[dict[str, str]] = field(default_factory=list)   # {"table", "name", "type"}
    measures: list[dict[str, str]] = field(default_factory=list)  # {"table", "name"}
    functions: list[str] = field(default_factory=list)            # the model's own DAX functions
    full_pages: list[str] = field(default_factory=list)           # lists that came back exactly full: maybe cut off
    columns_reported: int | None = None  # the sum of the tables' own column counts, to check the per-table lists

    def for_page(self) -> dict[str, Any]:
        return {"tables": self.tables, "columns": self.columns, "measures": self.measures,
                "functions": self.functions}

    def counts(self) -> dict[str, int]:
        return {"tables": len(self.tables), "columns": len(self.columns), "measures": len(self.measures),
                "functions": len(self.functions)}


async def read_catalog(reader: AppReader, limit: int = LIST_LIMIT) -> Catalog:
    """List tables, then each table's columns and measures, then the model's functions: metadata reads only.

    Column and measure items from Microsoft's server don't name their table, so each table is listed on its own
    and its items take the table's name. The tables' own column counts give a cross-check.
    """
    catalog = Catalog()
    tables = parse_items(await reader.read("table_operations", {"operation": "List"}))
    catalog.tables = sorted({str(name_of(t)) for t in tables})
    reported = [field_of(t, "columnCount") for t in tables]
    if reported and all(isinstance(n, int) for n in reported):
        catalog.columns_reported = sum(reported)
    for table in catalog.tables:
        for tool, target in (("column_operations", catalog.columns), ("measure_operations", catalog.measures)):
            request = {"operation": "List", "filter": {"tableNames": [table], "maxResults": limit}}
            items = parse_items(await reader.read(tool, request))
            if len(items) >= limit:
                catalog.full_pages.append(f"{tool}: one table's list")
            for item in items:
                entry = {"table": str(field_of(item, "tableName", "table") or table), "name": str(name_of(item))}
                if tool == "column_operations":
                    entry["type"] = str(field_of(item, "dataType", "type") or "")
                target.append(entry)
    try:  # DAX functions defined in the model (user-defined functions); older models may have none
        functions = parse_items(await reader.read("function_operations", {"operation": "List"}))
        catalog.functions = sorted({str(name_of(f)) for f in functions})
    except RefusedRead:
        raise
    except Exception:  # an engine without functions: autocomplete works without them
        catalog.functions = []
    return catalog


async def reconnect(reader: AppReader, file_hint: str, port: int | None = None) -> dict[str, Any]:
    """Close the app's connection and open a new one, so the server takes a fresh copy of the model.

    Disconnect, like Connect, is the app's own (decision log row 28), so it goes straight to the server.
    """
    if reader.pinned:
        await reader.call("connection_operations",
                          {"request": {"operation": "Disconnect", "connectionName": reader.pinned}})
    reader.pinned = None
    return await connect_to_desktop(reader, file_hint, port)


async def connect_to_desktop(reader: AppReader, file_hint: str, port: int | None = None) -> dict[str, Any]:
    """Find the Desktop model whose entry names `file_hint`, connect, and pin that connection for every read.

    The app makes these calls itself; Connect is app-only, so it goes straight to the server, not through
    `read`, which allows only metadata reads.
    """
    from probe_real_reads import connection_names, find_connection_name, find_desktop  # T-15's helpers

    listing = await reader.read("connection_operations", {"operation": "ListLocalInstances"})
    connection_string, seen = (f"Data Source=localhost:{port}", -1) if port else find_desktop(listing, file_hint)
    found: dict[str, Any] = {"instance_entries_seen": seen, "found": bool(connection_string)}
    if not connection_string:
        return found
    connected = text_of(await reader.call("connection_operations",
                                          {"request": {"operation": "Connect", "connectionString": connection_string}}))
    pinned = find_connection_name(connected)
    if pinned is None:  # Connect's reply may not name it (T-15); ListConnections does
        names = connection_names(await reader.read("connection_operations", {"operation": "ListConnections"}))
        pinned = names[0] if len(names) == 1 else None
    reader.pinned = pinned
    found["pinned"] = pinned is not None
    return found
