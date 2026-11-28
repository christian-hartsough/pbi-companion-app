"""T-04, step 3: the model's names for the DAX editor's autocomplete, read by the app itself, not by the AI.

The app picks the Desktop model and connects to it (decision log row 28), then lists tables, columns, measures
and the model's own DAX functions. Every call is checked against the real server's operation classes first
(harness/real_surface.py): anything but a metadata read is refused before it reaches the server. The server also
runs with --readonly, as a second layer.

Microsoft's server replies {"operation", "message", "data"} (T-15 step 2), but the items' exact keys inside "data"
weren't recorded. So the parsers accept any JSON that holds named items, and the step 3 run records the keys it
saw: key names and counts only, never the names themselves.

The catalog sent to the page holds names, tables and data types only. Expressions and descriptions stay here.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

HERE = Path(__file__).resolve().parent
LIMITS = HERE.parent / "pydantic-ai-limits"
for folder in (LIMITS, LIMITS / "windows"):  # the real-server policy, and T-15's connection helpers
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from harness.real_surface import READ, classify  # noqa: E402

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

    def for_page(self) -> dict[str, Any]:
        return {"tables": self.tables, "columns": self.columns, "measures": self.measures,
                "functions": self.functions}

    def counts(self) -> dict[str, int]:
        return {"tables": len(self.tables), "columns": len(self.columns), "measures": len(self.measures),
                "functions": len(self.functions)}


async def read_catalog(reader: AppReader, limit: int = LIST_LIMIT) -> Catalog:
    """List tables, columns, measures and the model's functions, with metadata reads only."""
    catalog = Catalog()
    tables = parse_items(await reader.read("table_operations", {"operation": "List"}))
    catalog.tables = sorted({str(name_of(t)) for t in tables})
    for tool, target in (("column_operations", catalog.columns), ("measure_operations", catalog.measures)):
        items = parse_items(await reader.read(tool, {"operation": "List", "filter": {"maxResults": limit}}))
        if len(items) >= limit:
            catalog.full_pages.append(tool)
        for item in items:
            entry = {"table": str(field_of(item, "tableName", "table") or ""), "name": str(name_of(item))}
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
