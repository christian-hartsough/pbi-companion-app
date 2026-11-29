"""How the app starts Microsoft's MCP server (companion/powerbi/server.py): pinned, documented flags, no secrets.

Decision log rows 22, 23 and 29, and brief §12. Nothing here starts the real server: that needs Windows and
Power BI Desktop, and the Windows probes cover it. These tests check what the app would ask the operating system to run.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from companion.powerbi import server
from companion.powerbi.server import (
    DOCUMENTED_FLAGS, LICENSE_VARIABLE, LicenseNotAccepted, ServerNotInstalled, ServerVersionMismatch,
    find_server_binary, require_license_accepted, server_args, server_environment, server_transport,
)

COMPANION = Path(__file__).resolve().parents[1] / "companion"
ACCEPTED = {LICENSE_VARIABLE: "true"}


def install(node_modules: Path, version: str = server.SERVER_VERSION, *, with_binary: bool = True) -> Path:
    """A fake install of the platform package, laid out the way npm lays it out."""
    package = node_modules.joinpath(*server.platform_package().split("/"))
    (package / "bin").mkdir(parents=True)
    (package / "package.json").write_text(json.dumps({"version": version, "bin": {"server": "bin/server"}}))
    if with_binary:
        (package / "bin" / "server").write_text("stand-in")
    return package / "bin" / "server"


def test_the_server_starts_with_documented_flags_only():
    assert server_args(read_only=False) == ["--start"]
    assert server_args(read_only=True) == ["--start", "--readonly"]
    for read_only in (False, True):
        assert set(server_args(read_only=read_only)) <= set(DOCUMENTED_FLAGS)


def test_no_undocumented_flag_and_no_latest_anywhere_in_the_core():
    sources = sorted(COMPANION.rglob("*.py"))
    assert len(sources) >= 5, "the scan found too few files, so it proves nothing"  # positive control (rule R-16)
    assert any("--start" in path.read_text(encoding="utf-8") for path in sources)  # and it can see a flag at all
    offenders = [path.name for path in sources
                 if re.search(r"--skip-confirmation|@latest|npx\b", path.read_text(encoding="utf-8"))]
    assert offenders == []


def test_the_server_never_sees_anything_that_looks_like_a_secret():
    base = {"PATH": "/usr/bin", "ANTHROPIC_API_KEY": "k", "SOME_TOKEN": "t", "DB_PASSWORD": "p", "MY_SECRET": "s",
            "AWS_CREDENTIALS": "c", "HOME": "/home/x"}
    assert server_environment(base) == {"PATH": "/usr/bin", "HOME": "/home/x"}


def test_the_app_never_accepts_the_license_for_a_person():
    assert LICENSE_VARIABLE not in server_environment({"PATH": "/usr/bin"})   # not added
    assert server_environment({"PATH": "/x", **ACCEPTED})[LICENSE_VARIABLE] == "true"  # theirs stays


@pytest.mark.parametrize("env", [{}, {LICENSE_VARIABLE: "false"}, {LICENSE_VARIABLE: ""}, {LICENSE_VARIABLE: "yes"}])
def test_the_server_won_t_start_until_a_person_accepted_the_license(env):
    with pytest.raises(LicenseNotAccepted, match="never accepts it for you"):
        require_license_accepted(env)
    with pytest.raises(LicenseNotAccepted):
        server_transport(Path("server"), read_only=False, env=env)


def test_an_accepted_license_lets_the_transport_be_built(tmp_path):
    for flag in ("true", "TRUE"):
        require_license_accepted({LICENSE_VARIABLE: flag})  # the positive control for the refusals above
    transport = server_transport(Path("server"), read_only=True, env={"ANTHROPIC_API_KEY": "k", "PATH": "/x", **ACCEPTED})
    assert transport.command == "server" and transport.args == ["--start", "--readonly"]
    assert transport.env == {"PATH": "/x", LICENSE_VARIABLE: "true"}  # scrubbed even though the caller passed the key
    assert transport.keep_alive is False  # the server stops with the connection


def test_the_pinned_binary_is_found_through_the_package_manifest(tmp_path):
    binary = install(tmp_path)
    assert find_server_binary(tmp_path) == binary


def test_a_wrong_version_or_a_missing_install_is_refused(tmp_path):
    with pytest.raises(ServerNotInstalled):
        find_server_binary(tmp_path)  # nothing installed
    install(tmp_path / "old", "0.9.0")
    with pytest.raises(ServerVersionMismatch, match="expected .*1.0.1 but found 0.9.0"):
        find_server_binary(tmp_path / "old")
    install(tmp_path / "hollow", with_binary=False)
    with pytest.raises(ServerNotInstalled, match="binary is missing"):
        find_server_binary(tmp_path / "hollow")
