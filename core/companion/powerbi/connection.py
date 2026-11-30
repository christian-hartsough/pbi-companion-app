"""App-managed Desktop connection and the T-25 reconnect policy (decision log rows 28 and 54).

Microsoft's modeling server answers from a copy of the model taken at Connect (B-04). Edits made in Desktop
are invisible until the app disconnects and connects again. This module is the one place that owns Connect /
Disconnect and the policy for *when* to reconnect — not the UI, and not ad hoc call sites.

Policy (row 54): reconnect before every snapshot, undo, and impact read. Not before every AI turn (cost without
extra honesty at those three gates), and not on a Desktop change signal (no reliable product hook yet).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Literal

# The three gates that must see a fresh model copy. Anything else is a no-op for ensure_fresh.
ReconnectReason = Literal["snapshot", "undo", "impact"]
DEFAULT_RECONNECT_REASONS: frozenset[str] = frozenset({"snapshot", "undo", "impact"})

Call = Callable[[str, dict[str, Any]], Awaitable[Any]]
OnPinned = Callable[[str | None], None]


class ReconnectFailed(RuntimeError):
    """Disconnect succeeded but Connect did not leave a usable pinned connection."""


def _text_of(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, (list, tuple)):
        return "\n".join(_text_of(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, default=str)
    for attr in ("content", "data", "text", "resource"):
        if hasattr(value, attr):
            return _text_of(getattr(value, attr))
    return str(value)


def _as_data(value: Any) -> Any:
    """Normalize a tool reply into its `data` payload when present."""
    if isinstance(value, dict) and "data" in value:
        return value["data"]
    text = _text_of(value)
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return None
    if isinstance(parsed, dict) and "data" in parsed:
        return parsed["data"]
    return parsed


def connection_string_for_hint(instances: Any, file_hint: str, port: int | None = None) -> tuple[str | None, int]:
    """Pick a Desktop instance by window title hint, or by port when given. Returns (connectionString, seen)."""
    if port is not None:
        return f"Data Source=localhost:{port}", -1
    data = instances if isinstance(instances, list) else (_as_data(instances) or [])
    if not isinstance(data, list):
        return None, 0
    hint = (file_hint or "").strip().lower()
    for index, entry in enumerate(data):
        if not isinstance(entry, dict):
            continue
        title = str(entry.get("parentWindowTitle") or "")
        if hint and hint not in title.lower():
            continue
        raw = entry.get("connectionString")
        if raw:
            return str(raw), index + 1
        entry_port = entry.get("port")
        if entry_port is not None:
            return f"Data Source=localhost:{entry_port}", index + 1
    return None, len(data)


def connection_names(listing: Any) -> list[str]:
    """Connection names from a ListConnections reply."""
    data = listing if isinstance(listing, list) else (_as_data(listing) or [])
    if not isinstance(data, list):
        return []
    names: list[str] = []
    for entry in data:
        if isinstance(entry, dict) and entry.get("connectionName"):
            names.append(str(entry["connectionName"]))
        elif isinstance(entry, str):
            names.append(entry)
    return names


@dataclass
class ConnectionHolder:
    """Holds the app's Desktop connection and reconnects when the T-25 policy says so (row 28 + row 54).

    `call` is an async (tool, args) → reply used for Connect / Disconnect / List*. Tests and Session pass
    `mcp.direct_call_tool`. `on_pinned` keeps PowerBIGovernance.pinned_connection in sync after reconnect.
    """

    call: Call
    file_hint: str = "Contoso Sales"
    connection_string: str | None = None
    port: int | None = None
    pinned: str | None = None
    reasons: frozenset[str] = field(default_factory=lambda: frozenset(DEFAULT_RECONNECT_REASONS))
    on_pinned: OnPinned | None = None
    log: list[dict[str, Any]] = field(default_factory=list)

    def _set_pinned(self, name: str | None) -> None:
        self.pinned = name
        if self.on_pinned is not None:
            self.on_pinned(name)

    async def connect(self) -> dict[str, Any]:
        """Find the Desktop model (or use a known connection string), Connect, and pin the name."""
        connection_string = self.connection_string
        seen = -1
        if not connection_string:
            listing = await self.call("connection_operations",
                                      {"request": {"operation": "ListLocalInstances"}})
            connection_string, seen = connection_string_for_hint(listing, self.file_hint, self.port)
        found: dict[str, Any] = {"instance_entries_seen": seen, "found": bool(connection_string)}
        if not connection_string:
            return found
        self.connection_string = connection_string
        await self.call("connection_operations",
                        {"request": {"operation": "Connect", "connectionString": connection_string}})
        listed = await self.call("connection_operations", {"request": {"operation": "ListConnections"}})
        names = connection_names(listed)
        pinned = names[0] if len(names) == 1 else (names[-1] if names else None)
        self._set_pinned(pinned)
        found["pinned"] = pinned is not None
        found["connection_name"] = pinned
        self.log.append({"event": "connect", "pinned": pinned, "at": time.time()})
        return found

    async def disconnect(self) -> None:
        if self.pinned:
            await self.call("connection_operations",
                            {"request": {"operation": "Disconnect", "connectionName": self.pinned}})
        self._set_pinned(None)
        self.log.append({"event": "disconnect", "at": time.time()})

    async def reconnect(self) -> dict[str, Any]:
        """Close the held connection and open a new one so the server takes a fresh model copy (B-04).

        Fail closed: if Connect does not pin a name, raise `ReconnectFailed`. The previous pin is already
        gone after Disconnect (the server dropped that session); callers must refuse the read/write.
        """
        previous = self.pinned
        started = time.perf_counter()
        await self.disconnect()
        found = await self.connect()
        found["reconnect_s"] = round(time.perf_counter() - started, 3)
        self.log.append({"event": "reconnect", "pinned": self.pinned, "reconnect_s": found["reconnect_s"],
                         "at": time.time()})
        if not self.pinned:
            raise ReconnectFailed(
                f"reconnect failed: no connection after Connect for {self.file_hint!r} "
                f"(previous pin was {previous!r})")
        found["pinned"] = True
        found["connection_name"] = self.pinned
        return found

    def requires_reconnect(self, reason: str) -> bool:
        return reason in self.reasons

    def bind_args(self, args: dict[str, Any]) -> dict[str, Any]:
        """Copy of `args` with `request.connectionName` bound to the held pin (row 28).

        After a reconnect the previous connection name is dead. Writes approved against the old pin must
        not keep targeting it; the connection is app-managed, so rewriting the name is safe.
        """
        if not isinstance(args, dict):
            return args
        out = dict(args)
        request = out.get("request")
        if not isinstance(request, dict):
            return out
        request = dict(request)
        if self.pinned:
            # Always pin after reconnect so the call hits the fresh session, not a stale name.
            request["connectionName"] = self.pinned
        else:
            request.pop("connectionName", None)
        out["request"] = request
        return out

    async def ensure_fresh(self, reason: ReconnectReason | str) -> dict[str, Any]:
        """Reconnect when `reason` is in the policy; otherwise record a skip and return without reconnecting.

        Raises `ReconnectFailed` when a required reconnect does not leave a pinned connection.
        """
        if not self.requires_reconnect(reason):
            entry = {"event": "ensure_fresh_skipped", "reason": reason, "at": time.time()}
            self.log.append(entry)
            return {"reconnected": False, "reason": reason, "skipped": True}
        found = await self.reconnect()
        entry = {"event": "ensure_fresh", "reason": reason, "pinned": self.pinned,
                 "reconnect_s": found.get("reconnect_s"), "at": time.time()}
        self.log.append(entry)
        return {"reconnected": True, "reason": reason, **found}


def mcp_call(mcp: Any) -> Call:
    """Adapt an MCPToolset (or anything with `direct_call_tool`) to ConnectionHolder.call."""

    async def call(tool: str, args: dict[str, Any]) -> Any:
        return await mcp.direct_call_tool(tool, args)

    return call
