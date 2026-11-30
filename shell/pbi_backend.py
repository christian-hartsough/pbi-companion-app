"""Power BI MCP backend for the product chat Session: Contoso fake (offline/CI) or Microsoft's pinned server.

Decision log rows 22, 28, 29 and 54. The real binary is never started in the cloud (row 22); this module only
builds the toolset / ConnectionHolder the Session will use. Connect is app-managed (row 28).
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic_ai.mcp import MCPToolset

PbiSource = Literal["fake", "real"]

# Default install layout used by the Windows probes (npm install --prefix .mcp-server …).
MCP_NODE_MODULES_ENV = "PBI_MCP_NODE_MODULES"


def default_mcp_node_modules() -> Path:
    return Path.cwd() / ".mcp-server" / "node_modules"


@dataclass
class PbiBackend:
    """What `build_session` needs to wire Power BI: toolset, governance, holder, and a file_key suggestion."""

    source: PbiSource
    toolset: MCPToolset
    gov: Any
    holder: Any
    file_key: str


def resolve_node_modules(explicit: Path | None = None) -> Path:
    """Where the pinned platform package lives: CLI flag, then env, then `.mcp-server/node_modules` under cwd."""
    if explicit is not None:
        return Path(explicit)
    from_env = os.environ.get(MCP_NODE_MODULES_ENV, "").strip()
    if from_env:
        return Path(from_env)
    return default_mcp_node_modules()


def file_key_for(source: PbiSource, *, file_key: str, file_hint: str) -> str:
    """Keep an explicit `--file-key`; for the real server, default to a slug of the Desktop file hint."""
    key = (file_key or "default").strip() or "default"
    if source == "fake" or key != "default":
        return key
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", (file_hint or "").strip()).strip("-").lower()
    return slug or "default"


def contoso_fake_backend(*, log_path: Path, file_hint: str = "Contoso Sales",
                         file_key: str = "default") -> PbiBackend:
    """Microsoft's request-shape Contoso fake under PowerBIGovernance (offline / CI). App already "connected"."""
    from companion.powerbi.connection import ConnectionHolder, mcp_call
    from companion.powerbi.policy import PowerBIGovernance
    from rig.fake_real_mcp import AUTOCONNECT_NAME, PORT
    from rig.scenario import real_pbi_toolset

    gov = PowerBIGovernance(pinned_connection=AUTOCONNECT_NAME)
    toolset = real_pbi_toolset(log_path)
    holder = ConnectionHolder(
        call=mcp_call(toolset),
        connection_string=f"Data Source=localhost:{PORT}",
        pinned=AUTOCONNECT_NAME,
        file_hint=file_hint,
        on_pinned=lambda name: setattr(gov, "pinned_connection", name),
    )
    gov.connection_holder = holder
    return PbiBackend(source="fake", toolset=toolset, gov=gov, holder=holder,
                      file_key=file_key_for("fake", file_key=file_key, file_hint=file_hint))


def microsoft_server_backend(*, file_hint: str = "Contoso Sales", port: int | None = None,
                             file_key: str = "default",
                             node_modules: Path | None = None,
                             read_only: bool = False) -> PbiBackend:
    """Pinned Microsoft MCP server + ConnectionHolder. Does not start the process; Session does on start.

    Requires a person-accepted license in the environment (row 23) and the pinned platform package installed
    under `node_modules`. Connect runs when Session starts (holder.pinned is None).
    """
    from companion.powerbi.connection import ConnectionHolder, mcp_call
    from companion.powerbi.policy import PowerBIGovernance
    from companion.powerbi.server import find_server_binary, server_environment, server_toolset

    binary = find_server_binary(resolve_node_modules(node_modules))
    env = server_environment()
    # Microsoft's own audit log, kept apart from ours (same pattern as the editor / T-15 probes).
    env["PBI_MODELING_MCP_AUDIT_LOG_PATH"] = tempfile.mkdtemp(prefix="pbi-mcp-audit-")
    toolset = server_toolset(binary, read_only=read_only, env=env)
    gov = PowerBIGovernance(pinned_connection=None)
    holder = ConnectionHolder(
        call=mcp_call(toolset),
        file_hint=file_hint,
        port=port,
        pinned=None,  # Session connects once the MCP child process is up (row 28)
        on_pinned=lambda name: setattr(gov, "pinned_connection", name),
    )
    gov.connection_holder = holder
    return PbiBackend(source="real", toolset=toolset, gov=gov, holder=holder,
                      file_key=file_key_for("real", file_key=file_key, file_hint=file_hint))


def build_pbi_backend(source: PbiSource, *, log_path: Path, file_hint: str = "Contoso Sales",
                      port: int | None = None, file_key: str = "default",
                      node_modules: Path | None = None) -> PbiBackend:
    """Select Contoso fake or Microsoft's pinned server for the product chat Session."""
    if source == "real":
        return microsoft_server_backend(file_hint=file_hint, port=port, file_key=file_key,
                                        node_modules=node_modules, read_only=False)
    return contoso_fake_backend(log_path=log_path, file_hint=file_hint, file_key=file_key)
