"""Discover open Power BI Desktop models for the workbench launch list (T-42).

Live path uses Microsoft's MCP `connection_operations` ListLocalInstances (same shape as
ConnectionHolder.connect). Contoso stand-ins stay for `--demo` / `--pbi fake` only. Never starts
Microsoft's binary here (row 22) — callers pass an already-wired MCP call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Literal

Call = Callable[[str, dict[str, Any]], Awaitable[Any]]
DiscoveryMode = Literal["demo", "fake", "live"]

EMPTY_MESSAGE = "Open a model in Power BI Desktop"


def _as_data(value: Any) -> Any:
    """Normalize a tool reply into its `data` payload when present (same idea as ConnectionHolder)."""
    import json

    if isinstance(value, dict) and "data" in value:
        return value["data"]
    text = value if isinstance(value, str) else (
        json.dumps(value, default=str) if isinstance(value, (dict, list)) else str(value or "")
    )
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return None
    if isinstance(parsed, dict) and "data" in parsed:
        return parsed["data"]
    return parsed
DEMO_OPEN_PROJECTS: list[dict[str, str]] = [
    {
        "id": "contoso-sales",
        "name": "Contoso Sales",
        "path": r"C:\Users\Contoso\Documents\Contoso Sales.pbip",
        "source": "demo",
    },
    {
        "id": "throwaway-model",
        "name": "Throwaway Model",
        "path": r"C:\Users\Contoso\Documents\Throwaway Model.pbip",
        "source": "demo",
    },
]


def slug_project_id(title: str, port: Any = None) -> str:
    """Stable id from Desktop window title (and port when present)."""
    base = re.sub(r"[^a-zA-Z0-9._-]+", "-", (title or "").strip()).strip("-").lower()
    if not base:
        base = "desktop-model"
    if port is not None and str(port).strip():
        return f"{base}-{port}"
    return base


def display_name_from_title(title: str) -> str:
    """Strip the usual ' - Power BI Desktop' suffix for the UI label."""
    text = (title or "").strip()
    for suffix in (" - Power BI Desktop", " – Power BI Desktop", " — Power BI Desktop"):
        if text.endswith(suffix):
            return text[: -len(suffix)].strip() or text
    return text or "Untitled model"


def projects_from_instances(instances: Any, *, source: str = "live") -> list[dict[str, str]]:
    """Map ListLocalInstances `data` (or a raw reply) to open-project rows for the UI."""
    data = instances if isinstance(instances, list) else (_as_data(instances) or [])
    if not isinstance(data, list):
        return []
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in data:
        if not isinstance(entry, dict):
            continue
        title = str(entry.get("parentWindowTitle") or "").strip()
        port = entry.get("port")
        connection_string = entry.get("connectionString")
        if not title and port is None and not connection_string:
            continue
        name = display_name_from_title(title) if title else f"Desktop model ({port})"
        project_id = slug_project_id(name, port)
        if project_id in seen:
            project_id = slug_project_id(title or name, f"{port}-dup")
        seen.add(project_id)
        row: dict[str, str] = {
            "id": project_id,
            "name": name,
            "source": source,
        }
        if title:
            row["path"] = title  # Desktop title is the discoverable identity (no PBIP path from MCP)
        if connection_string:
            row["connection_string"] = str(connection_string)
        if port is not None:
            row["port"] = str(port)
        out.append(row)
    return out


@dataclass
class DiscoveryResult:
    """Honest discovery payload for the launch list and header dropdown."""

    ok: bool
    mode: DiscoveryMode
    projects: list[dict[str, str]] = field(default_factory=list)
    empty: bool = False
    message: str | None = None
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "mode": self.mode,
            "projects": list(self.projects),
            "empty": self.empty,
            "message": self.message,
            "error": self.error,
        }


def demo_discovery_result() -> DiscoveryResult:
    """Contoso stand-ins for `--demo` (and UI-only offline)."""
    return DiscoveryResult(
        ok=True,
        mode="demo",
        projects=list(DEMO_OPEN_PROJECTS),
        empty=False,
        message="Demo list — Contoso stand-ins (not live Desktop).",
    )


async def discover_open_projects(call: Call, *, mode: DiscoveryMode = "live") -> DiscoveryResult:
    """List Desktop instances via MCP. Empty when none; error when the call fails."""
    try:
        listing = await call(
            "connection_operations",
            {"request": {"operation": "ListLocalInstances"}},
        )
    except Exception as error:  # MCP/tool failure — keep MCP up; UI shows Refresh
        return DiscoveryResult(
            ok=False,
            mode=mode,
            projects=[],
            empty=True,
            message=None,
            error=f"Could not discover open models: {type(error).__name__}: {error}"[:240],
        )
    projects = projects_from_instances(listing, source=mode)
    if not projects:
        return DiscoveryResult(
            ok=True,
            mode=mode,
            projects=[],
            empty=True,
            message=EMPTY_MESSAGE,
        )
    return DiscoveryResult(
        ok=True,
        mode=mode,
        projects=projects,
        empty=False,
        message="Projects open in Power BI Desktop." if mode == "live" else "Fake Desktop instances (offline).",
    )
