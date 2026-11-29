"""Starting Microsoft's Power BI Modeling MCP server: the pinned binary, documented flags only, no secrets.

Decision log rows 22, 23 and 29, and brief §12:
- **Pinned.** One exact version, never a floating tag, and never Microsoft's npm launcher, which downloads a missing
  platform package at run time. The app starts the platform package's own binary, found through its package.json.
- **Documented flags only:** `--start`, plus `--readonly` where used (Microsoft's README, read 2026-11-27). An
  undocumented flag can change or vanish in an update, and the one we saw did nothing (row 29).
- **No secrets.** The server never sees an environment variable that looks like a credential, so the Claude key
  can't reach it.
- **A person accepts Microsoft's license.** The app never sets the license variable for them (row 23). It refuses
  to start the server until they have set it themselves, and says where to read the license.
"""

from __future__ import annotations

import json
import os
import platform
import sys
from collections.abc import Mapping
from pathlib import Path

from fastmcp.client.transports import StdioTransport
from pydantic_ai.mcp import MCPToolset

SERVER_PACKAGE = "@microsoft/powerbi-modeling-mcp"
SERVER_VERSION = "1.0.1"  # pinned to one exact version (brief §12)
EULA_URL = "https://go.microsoft.com/fwlink/?LinkId=2381247"
LICENSE_VARIABLE = "PBI_MODELING_MCP_ACCEPT_EULA"
DOCUMENTED_FLAGS = ("--start", "--readonly")
SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL")


class LicenseNotAccepted(RuntimeError):
    """A person has not accepted Microsoft's license for the server in this process."""


class ServerNotInstalled(FileNotFoundError):
    """The pinned server isn't where the app was told to look."""


class ServerVersionMismatch(RuntimeError):
    """The installed server isn't the pinned version."""


def platform_package() -> str:
    """Name the platform package the way Microsoft's launcher does: <package>-<os>-<cpu>."""
    cpu = platform.machine().lower()
    cpu = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(cpu, cpu)
    return f"{SERVER_PACKAGE}-{sys.platform}-{cpu}"  # sys.platform is "win32" on Windows, as in Node


def find_server_binary(node_modules: Path) -> Path:
    """Find the pinned server binary through the platform package's own package.json, as the launcher does.

    Raises `ServerNotInstalled` when the package or its binary is missing, and `ServerVersionMismatch` when the
    installed version isn't the pinned one.
    """
    package_dir = node_modules.joinpath(*platform_package().split("/"))
    try:
        manifest = json.loads((package_dir / "package.json").read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ServerNotInstalled(f"{platform_package()} is not installed under {node_modules}") from error
    if manifest.get("version") != SERVER_VERSION:
        raise ServerVersionMismatch(
            f"expected {platform_package()}@{SERVER_VERSION} but found {manifest.get('version')}")
    entry = manifest["bin"] if isinstance(manifest["bin"], str) else next(iter(manifest["bin"].values()))
    binary = package_dir / entry
    if not binary.exists():
        raise ServerNotInstalled(f"the server binary is missing: {binary}")
    return binary


def server_args(*, read_only: bool) -> list[str]:
    """The flags the server starts with: documented ones only."""
    return ["--start", "--readonly"] if read_only else ["--start"]


def server_environment(base: Mapping[str, str] | None = None) -> dict[str, str]:
    """`base` (the app's own environment by default) minus anything that looks like a secret.

    It never adds the license variable: if a person has set it, it's in `base` and stays; if not, it stays unset.
    """
    source = os.environ if base is None else base
    return {name: value for name, value in source.items()
            if not any(marker in name.upper() for marker in SECRET_MARKERS)}


def require_license_accepted(env: Mapping[str, str]) -> None:
    """Refuse to start the server until a person has accepted Microsoft's license for this process."""
    if env.get(LICENSE_VARIABLE, "").lower() != "true":
        raise LicenseNotAccepted(
            f"Read Microsoft's license for the server first: {EULA_URL}. If you accept it, set "
            f"{LICENSE_VARIABLE}=true before starting the app. The app never accepts it for you.")


def server_transport(binary: Path, *, read_only: bool, env: Mapping[str, str] | None = None) -> StdioTransport:
    """The server as a child process over stdio. It stops when the connection closes (`keep_alive=False`)."""
    environment = server_environment(env)  # always scrubbed, even if the caller built `env`
    require_license_accepted(environment)
    return StdioTransport(command=str(binary), args=server_args(read_only=read_only), env=environment,
                          keep_alive=False)


def server_toolset(binary: Path, *, read_only: bool, env: Mapping[str, str] | None = None) -> MCPToolset:
    """Pydantic AI's MCP client for the server. The app wraps it in the checkpoint before the model sees it."""
    return MCPToolset(server_transport(binary, read_only=read_only, env=env))
