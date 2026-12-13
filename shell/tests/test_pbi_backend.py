"""Product chat Power BI backend switch: Contoso fake vs Microsoft's pinned server wiring (offline).

These tests never start Microsoft's binary (row 22 / PH-08). They prove the Session build path selects the
right toolset and ConnectionHolder, and that the real path refuses without a person-accepted license.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
CORE = HERE.parent / "core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from companion.powerbi import server  # noqa: E402
from companion.powerbi.server import LICENSE_VARIABLE, LicenseNotAccepted  # noqa: E402
from shell.chat import parse_args  # noqa: E402
from shell.pbi_backend import (  # noqa: E402
    build_pbi_backend,
    contoso_fake_backend,
    file_key_for,
    microsoft_server_backend,
    resolve_node_modules,
)


def install_pinned(node_modules: Path, version: str = server.SERVER_VERSION) -> Path:
    """Stand-in platform package layout (same helper shape as core/tests/test_powerbi_server.py)."""
    package = node_modules.joinpath(*server.platform_package().split("/"))
    (package / "bin").mkdir(parents=True)
    (package / "package.json").write_text(json.dumps({"version": version, "bin": {"server": "bin/server"}}))
    binary = package / "bin" / "server"
    binary.write_text("stand-in-binary\n")
    return binary


def test_shell_parse_args_defaults_to_fake_pbi():
    opts = parse_args(["--demo"])
    assert opts.pbi == "fake"
    assert opts.file == "Contoso Sales"
    assert opts.port is None
    assert opts.mcp_node_modules is None


def test_shell_parse_args_profile_defaults_to_real_pbi():
    """T-42: --profile implies live Desktop (--pbi real); --pbi fake remains an explicit opt-out."""
    opts = parse_args(["--profile", "endpoint.json"])
    assert opts.pbi == "real"
    opted = parse_args(["--profile", "endpoint.json", "--pbi", "fake"])
    assert opted.pbi == "fake"


def test_shell_parse_args_accepts_real_pbi_and_file():
    opts = parse_args(["--profile", "endpoint.json", "--pbi", "real", "--file", "Throwaway Model",
                       "--port", "54321", "--mcp-node-modules", "/tmp/nm", "--file-key", "keep-me"])
    assert opts.pbi == "real"
    assert opts.file == "Throwaway Model"
    assert opts.port == 54321
    assert opts.mcp_node_modules == Path("/tmp/nm")
    assert opts.file_key == "keep-me"


def test_file_key_for_slugs_desktop_hint_on_real_default():
    assert file_key_for("fake", file_key="default", file_hint="Contoso Sales") == "default"
    assert file_key_for("real", file_key="default", file_hint="Contoso Sales") == "contoso-sales"
    assert file_key_for("real", file_key="explicit", file_hint="Contoso Sales") == "explicit"


def test_contoso_fake_backend_pre_pins_and_uses_real_shape_toolset(tmp_path: Path):
    backend = contoso_fake_backend(log_path=tmp_path / "log.jsonl", file_hint="Contoso Sales",
                                   file_key="demo-key")
    assert backend.source == "fake"
    assert backend.holder.pinned is not None
    assert backend.gov.pinned_connection == backend.holder.pinned
    assert backend.gov.connection_holder is backend.holder
    assert backend.file_key == "demo-key"
    # Transport points at the Contoso fake script, not a Microsoft binary.
    transport = backend.toolset.client.transport
    assert "python" in Path(transport.command).name.lower() or transport.command == sys.executable
    assert any("fake_real_mcp.py" in str(a) for a in transport.args)


def test_microsoft_server_backend_refuses_without_license(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    install_pinned(tmp_path)
    monkeypatch.delenv(LICENSE_VARIABLE, raising=False)
    with pytest.raises(LicenseNotAccepted, match="never accepts it for you"):
        microsoft_server_backend(node_modules=tmp_path, file_hint="Throwaway")


def test_microsoft_server_backend_wires_pinned_binary_and_unpinned_holder(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Wiring only: transport targets the stand-in binary; Session would start it (not done here)."""
    binary = install_pinned(tmp_path)
    monkeypatch.setenv(LICENSE_VARIABLE, "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-reach-server")
    backend = microsoft_server_backend(node_modules=tmp_path, file_hint="Throwaway Model",
                                       file_key="default", port=9999)
    assert backend.source == "real"
    assert backend.holder.pinned is None  # Connect waits until Session starts the MCP child
    assert backend.gov.pinned_connection is None
    assert backend.holder.file_hint == "Throwaway Model"
    assert backend.holder.port == 9999
    assert backend.file_key == "throwaway-model"
    transport = backend.toolset.client.transport
    assert Path(transport.command) == binary
    assert transport.args == ["--start"]  # chat needs writes; documented flags only (row 29)
    assert LICENSE_VARIABLE in transport.env
    assert "ANTHROPIC_API_KEY" not in transport.env  # secrets scrubbed (row 23 / server.py)
    assert transport.keep_alive is False


def test_build_pbi_backend_switches_on_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake = build_pbi_backend("fake", log_path=tmp_path / "a.jsonl")
    assert fake.source == "fake" and fake.holder.pinned is not None

    install_pinned(tmp_path / "nm")
    monkeypatch.setenv(LICENSE_VARIABLE, "true")
    real = build_pbi_backend("real", log_path=tmp_path / "b.jsonl", node_modules=tmp_path / "nm",
                             file_hint="My Model")
    assert real.source == "real" and real.holder.pinned is None


def test_resolve_node_modules_prefers_flag_then_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PBI_MCP_NODE_MODULES", str(tmp_path / "from-env"))
    assert resolve_node_modules(tmp_path / "flag") == tmp_path / "flag"
    assert resolve_node_modules(None) == tmp_path / "from-env"
