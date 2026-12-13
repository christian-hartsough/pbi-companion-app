"""Read live Desktop model inventory for Model / Code stages (T-42).

Uses the product Session's MCP + ConnectionHolder (same path as `--pbi real`). Offline tests
inject a fake call; Windows verification of real Desktop stays with the owner (row 22).
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from shell import metadata as md
from shell.discovery import (
    DEMO_OPEN_PROJECTS,
    DiscoveryMode,
    DiscoveryResult,
    demo_discovery_result,
    discover_open_projects,
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", (text or "").strip()).strip("-").lower() or "item"


def _table_kind(label: str) -> str:
    lowered = label.lower()
    if lowered.startswith("fact") or " fact" in lowered:
        return "Fact"
    return "Dim"


def catalog_to_model_tables(catalog: md.Catalog) -> list[dict[str, Any]]:
    """Shape AppReader catalog into Model-stage table nodes."""
    by_table: dict[str, list[dict[str, str]]] = {t: [] for t in catalog.tables}
    for col in catalog.columns:
        table = col.get("table") or ""
        if table not in by_table:
            by_table[table] = []
        name = col.get("name") or ""
        kind = "key" if name.lower().endswith("key") else "column"
        by_table[table].append({"name": name, "kind": kind})
    for measure in catalog.measures:
        table = measure.get("table") or ""
        if table not in by_table:
            by_table[table] = []
        by_table[table].append({"name": measure.get("name") or "", "kind": "measure"})
    tables: list[dict[str, Any]] = []
    for label in catalog.tables or sorted(by_table):
        tables.append({
            "id": _slug(label),
            "label": label,
            "kind": _table_kind(label),
            "fields": by_table.get(label, []),
        })
    return tables


def catalog_to_calcs(catalog: md.Catalog, expressions: dict[tuple[str, str], str] | None = None) -> list[dict[str, Any]]:
    """Measures (and expression-bearing columns when known) for the Code dock."""
    exprs = expressions or {}
    calcs: list[dict[str, Any]] = []
    for measure in catalog.measures:
        table = measure.get("table") or ""
        name = measure.get("name") or ""
        if not name:
            continue
        expression = exprs.get((table, name), "")
        formula = f"{name} =\n{expression}" if expression else f"{name} =\n/* expression not loaded */"
        calcs.append({
            "id": _slug(f"{table}-{name}"),
            "kind": "measure",
            "name": name,
            "table": table,
            "formula": formula,
            "ref": f"[{name}]",
        })
    return calcs


def relationships_from_reply(raw: Any) -> list[dict[str, Any]]:
    """Best-effort parse of relationship_operations List into Model edges."""
    items = md.parse_items(md.text_of(raw) if not isinstance(raw, str) else raw)
    if not items and isinstance(raw, (dict, list)):
        data = raw.get("data") if isinstance(raw, dict) else raw
        if isinstance(data, list):
            items = [i for i in data if isinstance(i, dict)]
    edges: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        from_table = str(item.get("fromTable") or item.get("from_table") or "")
        to_table = str(item.get("toTable") or item.get("to_table") or "")
        from_col = str(item.get("fromColumn") or item.get("from_column") or "")
        to_col = str(item.get("toColumn") or item.get("to_column") or "")
        if not from_table or not to_table:
            continue
        name = str(item.get("name") or f"{from_table}-{to_table}")
        cardinality = str(item.get("cardinality") or item.get("type") or "Many to one (*:1)")
        cross = str(item.get("crossFilteringBehavior") or item.get("crossFilter") or "Single")
        active = item.get("isActive")
        if active is None:
            active = True
        edges.append({
            "id": _slug(name) or f"rel-{index}",
            "from": _slug(from_table),
            "to": _slug(to_table),
            "fromColumn": from_col,
            "toColumn": to_col,
            "cardinality": cardinality,
            "active": bool(active),
            "crossFilter": cross,
        })
    return edges


async def read_measure_expressions(reader: md.AppReader, catalog: md.Catalog) -> dict[tuple[str, str], str]:
    """Fetch measure expressions (List when present; Get for gaps on the real server)."""
    out: dict[tuple[str, str], str] = {}
    for table in catalog.tables:
        request = {"operation": "List", "filter": {"tableNames": [table], "maxResults": md.LIST_LIMIT}}
        items = md.parse_items(await reader.read("measure_operations", request))
        for item in items:
            name = str(md.name_of(item) or "")
            expr = md.field_of(item, "expression")
            if name and isinstance(expr, str) and expr.strip():
                out[(table, name)] = expr
        missing = [
            m for m in catalog.measures
            if m.get("table") == table and (table, m.get("name") or "") not in out
        ]
        if not missing:
            continue
        refs = [{"name": m["name"], "tableName": table} for m in missing if m.get("name")]
        if not refs:
            continue
        try:
            got = md.parse_items(await reader.read(
                "measure_operations",
                {"operation": "Get", "references": refs},
            ))
        except Exception:
            continue
        for item in got:
            name = str(md.name_of(item) or "")
            expr = md.field_of(item, "expression")
            item_table = str(md.field_of(item, "tableName", "table") or table)
            if name and isinstance(expr, str):
                out[(item_table, name)] = expr
    return out


async def load_model_inventory(call, *, pinned: str | None) -> dict[str, Any]:
    """Metadata-only inventory for Model + Code after Connect."""
    reader = md.AppReader(call=call, pinned=pinned)
    catalog = await md.read_catalog(reader)
    expressions = await read_measure_expressions(reader, catalog)
    edges: list[dict[str, Any]] = []
    try:
        raw = await reader.read("relationship_operations", {"operation": "List"})
        edges = relationships_from_reply(raw)
    except md.RefusedRead:
        raise
    except Exception:
        edges = []
    return {
        "ok": True,
        "tables": catalog_to_model_tables(catalog),
        "edges": edges,
        "calcs": catalog_to_calcs(catalog, expressions),
        "counts": catalog.counts(),
    }


def run_on_session(session: Any, coro_factory, timeout: float = 60.0) -> Any:
    """Run an async factory on the Session event loop (MCP must already be up)."""
    if not session.wait_started(timeout):
        raise RuntimeError("the session is still starting")
    loop = session._loop
    future = asyncio.run_coroutine_threadsafe(coro_factory(), loop)
    return future.result(timeout)


def session_mcp_call(session: Any):
    """Async (tool, args) → reply bound to the Session's MCP toolset."""
    mcp = getattr(session, "mcp", None)
    if mcp is None:
        raise RuntimeError("no Power BI MCP toolset on this session")

    async def call(tool: str, args: dict[str, Any]) -> Any:
        return await mcp.direct_call_tool(tool, args)

    return call


def list_open_projects_for_session(session: Any, *, mode: DiscoveryMode) -> dict[str, Any]:
    """Sync discovery for the workbench expose hook."""
    if mode == "demo":
        return demo_discovery_result().as_dict()
    try:
        call = session_mcp_call(session)

        async def _run() -> DiscoveryResult:
            return await discover_open_projects(call, mode=mode)

        return run_on_session(session, _run).as_dict()
    except Exception as error:
        return DiscoveryResult(
            ok=False,
            mode=mode,
            projects=[],
            empty=True,
            error=f"Could not discover open models: {type(error).__name__}: {error}"[:240],
        ).as_dict()


def connect_session_to_project(session: Any, *, file_hint: str, port: int | None = None,
                               connection_string: str | None = None) -> dict[str, Any]:
    """Retarget ConnectionHolder and Connect (or reconnect) to the chosen Desktop model."""
    holder = getattr(session, "connection_holder", None)
    if holder is None:
        return {"ok": False, "error": "no ConnectionHolder on this session"}
    holder.file_hint = file_hint or holder.file_hint
    if port is not None:
        holder.port = port
    if connection_string:
        holder.connection_string = connection_string
    else:
        # Force ListLocalInstances path when switching files without a known string.
        holder.connection_string = None

    async def _run() -> dict[str, Any]:
        if holder.pinned:
            found = await holder.reconnect()
        else:
            found = await holder.connect()
        if not found.get("pinned"):
            return {
                "ok": False,
                "error": (f"no open Power BI Desktop model matched {holder.file_hint!r}; "
                          "open the model and try again"),
                "desktop": found,
            }
        # Keep durable history / canvas keyed to the live model.
        slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", holder.file_hint.strip()).strip("-").lower()
        if slug:
            session.file_key = slug
            session.gov.file_key = slug
        return {"ok": True, "desktop": found, "file_key": session.file_key, "pinned": holder.pinned}

    try:
        return run_on_session(session, _run)
    except Exception as error:
        return {"ok": False, "error": f"{type(error).__name__}: {error}"[:240]}


def model_inventory_for_session(session: Any, *, mode: DiscoveryMode) -> dict[str, Any]:
    """Sync Model/Code inventory. Demo returns Contoso-shaped empty signal (UI keeps fixtures)."""
    if mode == "demo":
        return {
            "ok": True,
            "mode": "demo",
            "tables": [],
            "edges": [],
            "calcs": [],
            "demo": True,
            "message": "Contoso demo fixtures (not live Desktop).",
        }
    holder = getattr(session, "connection_holder", None)
    if holder is not None and holder.pinned is None:
        # Soft Connect before reading (same as send).
        reason = session._require_desktop_connection()
        if reason:
            return {"ok": False, "mode": mode, "error": reason, "tables": [], "edges": [], "calcs": []}
    try:
        call = session_mcp_call(session)
        pinned = holder.pinned if holder is not None else None

        async def _run() -> dict[str, Any]:
            inv = await load_model_inventory(call, pinned=pinned)
            inv["mode"] = mode
            return inv

        return run_on_session(session, _run)
    except Exception as error:
        return {
            "ok": False,
            "mode": mode,
            "error": f"Could not read model inventory: {type(error).__name__}: {error}"[:240],
            "tables": [],
            "edges": [],
            "calcs": [],
        }


def demo_projects() -> list[dict[str, str]]:
    return list(DEMO_OPEN_PROJECTS)
