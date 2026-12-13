"""T-42: Desktop open-model discovery (offline fakes; never starts Microsoft's binary)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
CORE = HERE.parent / "core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from companion.powerbi.server import LICENSE_VARIABLE  # noqa: E402
from shell.chat import parse_args, require_real_pbi_ready  # noqa: E402
from shell.discovery import (  # noqa: E402
    DEMO_OPEN_PROJECTS,
    EMPTY_MESSAGE,
    demo_discovery_result,
    discover_open_projects,
    display_name_from_title,
    projects_from_instances,
    slug_project_id,
)
from shell.live_model import (  # noqa: E402
    catalog_to_calcs,
    catalog_to_model_tables,
    list_open_projects_for_session,
    model_inventory_for_session,
)
from shell.metadata import Catalog  # noqa: E402
from shell.pbi_backend import contoso_fake_backend  # noqa: E402
from shell.workbench import pbi_mode_for, workbench_functions, workbench_page_config  # noqa: E402


def test_projects_from_instances_maps_desktop_titles():
    rows = projects_from_instances([
        {
            "connectionString": "Data Source=localhost:51234",
            "parentWindowTitle": "Throwaway - Power BI Desktop",
            "port": 51234,
        }
    ])
    assert len(rows) == 1
    assert rows[0]["name"] == "Throwaway"
    assert rows[0]["port"] == "51234"
    assert "throwaway" in rows[0]["id"]


def test_display_name_strips_desktop_suffix():
    assert display_name_from_title("Contoso Sales - Power BI Desktop") == "Contoso Sales"
    assert slug_project_id("Contoso Sales", 1).startswith("contoso-sales")


def test_demo_discovery_result_is_contoso_only():
    result = demo_discovery_result()
    assert result.ok and result.mode == "demo"
    assert result.projects == DEMO_OPEN_PROJECTS
    assert "Demo" in (result.message or "")


def test_discover_open_projects_empty_and_error():
    async def empty_call(tool, args):
        assert args["request"]["operation"] == "ListLocalInstances"
        return {"operation": "ListLocalInstances", "data": []}

    empty = asyncio.run(discover_open_projects(empty_call, mode="live"))
    assert empty.ok and empty.empty
    assert empty.message == EMPTY_MESSAGE
    assert empty.projects == []

    async def boom(_tool, _args):
        raise RuntimeError("mcp down")

    failed = asyncio.run(discover_open_projects(boom, mode="live"))
    assert not failed.ok and failed.error
    assert "mcp down" in failed.error


def test_parse_args_profile_implies_real_pbi():
    opts = parse_args(["--profile", "endpoint.json"])
    assert opts.pbi == "real"
    opts_fake = parse_args(["--profile", "endpoint.json", "--pbi", "fake"])
    assert opts_fake.pbi == "fake"
    opts_demo = parse_args(["--demo"])
    assert opts_demo.pbi == "fake"


def test_require_real_pbi_ready_messages_when_eula_missing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv(LICENSE_VARIABLE, raising=False)
    opts = parse_args(["--profile", "endpoint.json"])
    msg = require_real_pbi_ready(opts)
    assert msg and LICENSE_VARIABLE in msg and "--pbi fake" in msg
    monkeypatch.setenv(LICENSE_VARIABLE, "true")
    assert require_real_pbi_ready(opts) is None
    assert require_real_pbi_ready(parse_args(["--demo"])) is None


def test_workbench_page_config_live_starts_without_contoso():
    opts = parse_args(["--profile", "endpoint.json"])
    cfg = workbench_page_config(opts)
    assert cfg["demo"] is False
    assert cfg["pbiMode"] == "live"
    assert cfg["openProjects"] == []

    demo_opts = parse_args(["--demo"])
    demo_cfg = workbench_page_config(demo_opts)
    assert demo_cfg["demo"] is True
    assert demo_cfg["pbiMode"] == "demo"
    assert len(demo_cfg["openProjects"]) >= 2


def test_pbi_mode_for_profile_fake():
    opts = parse_args(["--profile", "endpoint.json", "--pbi", "fake"])
    assert pbi_mode_for(opts) == "fake"


def test_catalog_shapes_model_and_calcs():
    catalog = Catalog(
        tables=["Sales", "Date"],
        columns=[{"table": "Sales", "name": "Amount", "type": "Decimal"},
                 {"table": "Sales", "name": "ProductKey", "type": "Int64"}],
        measures=[{"table": "Sales", "name": "Total Sales"}],
    )
    tables = catalog_to_model_tables(catalog)
    assert {t["label"] for t in tables} == {"Sales", "Date"}
    sales = next(t for t in tables if t["label"] == "Sales")
    assert any(f["name"] == "ProductKey" and f["kind"] == "key" for f in sales["fields"])
    assert any(f["name"] == "Total Sales" and f["kind"] == "measure" for f in sales["fields"])
    calcs = catalog_to_calcs(catalog, {("Sales", "Total Sales"): "SUM(Sales[Amount])"})
    assert calcs[0]["formula"].startswith("Total Sales =")
    assert "SUM(Sales[Amount])" in calcs[0]["formula"]


def _fake_session(tmp_path: Path):
    from companion.agent import build_agent
    from companion.session import Session
    from pydantic_ai.models.function import FunctionModel

    backend = contoso_fake_backend(log_path=tmp_path / "log.jsonl")

    async def stream(messages, info):
        yield "ok"

    agent = build_agent(FunctionModel(stream_function=stream), {}, backend.toolset, backend.gov)
    session = Session(
        agent,
        backend.gov,
        data_root_path=tmp_path / "data",
        file_key=backend.file_key,
        mcp=backend.toolset,
        connection_holder=backend.holder,
    )
    return session


def test_list_open_projects_via_contoso_fake_session(tmp_path: Path):
    """Fake MCP ListLocalInstances → Contoso project (no Microsoft binary)."""
    session = _fake_session(tmp_path)
    session.start(wait_s=30)
    try:
        result = list_open_projects_for_session(session, mode="fake")
        assert result["ok"] is True
        assert result["mode"] == "fake"
        assert any("Contoso" in p["name"] for p in result["projects"])

        inv = model_inventory_for_session(session, mode="fake")
        assert inv["ok"] is True
        assert inv["tables"]
        assert inv["calcs"]
    finally:
        session.close()


def test_list_open_projects_empty_when_fake_has_no_instances(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("FAKE_REAL_MCP_NO_INSTANCES", "1")
    session = _fake_session(tmp_path)
    session.start(wait_s=30)
    try:
        result = list_open_projects_for_session(session, mode="fake")
        assert result["ok"] is True
        assert result["empty"] is True
        assert result["projects"] == []
        assert result["message"] == EMPTY_MESSAGE
    finally:
        session.close()


def test_workbench_exposes_discovery_hooks():
    from shell.chat import ChatApp
    from shell.reporter import Reporter

    opts = parse_args(["--demo"])
    app = ChatApp(session=object(), reporter=Reporter(None))
    names = [fn.__name__ for fn in workbench_functions(app, opts)]
    assert "list_open_projects" in names
    assert "connect_open_project" in names
    assert "get_model_inventory" in names
