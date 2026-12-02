"""Canvas design spec validation, locks, prompt determinism, stale detection, persistence."""

from __future__ import annotations

import pytest

from companion.governance.canvas_store import (
    CANVAS_SCHEMA_VERSION,
    MAX_CANVAS_VERSIONS_PER_FILE,
    CanvasDesignStore,
    apply_element_patch,
    build_blueprint_markdown,
    compile_prompt,
    default_design_spec,
    is_preview_stale,
    normalize_position,
    spec_fingerprint,
    validate_design_spec,
)


def test_normalize_position_clamps_and_keeps_min_size():
    box = normalize_position({"x": -0.2, "y": 0.95, "width": 0.2, "height": 0.2})
    assert box is not None
    assert box["x"] == 0.0
    assert box["y"] + box["height"] <= 1.0
    assert box["width"] >= 0.02
    assert normalize_position(None) is None


def test_validate_design_spec_rejects_bad_type_and_hex():
    raw = default_design_spec()
    raw["elements"][0]["type"] = "power_bi_visual"
    with pytest.raises(ValueError, match="unsupported element type"):
        validate_design_spec(raw)
    raw = default_design_spec()
    raw["style"]["palette"] = ["not-a-color"]
    with pytest.raises(ValueError, match="invalid HEX"):
        validate_design_spec(raw)


def test_validate_design_spec_rejects_duplicate_ids():
    raw = default_design_spec()
    raw["elements"].append(dict(raw["elements"][0]))
    with pytest.raises(ValueError, match="duplicate element id"):
        validate_design_spec(raw)


def test_locked_element_refuses_move_and_delete():
    spec = default_design_spec()
    locked = next(e for e in spec["elements"] if e["locked"])
    with pytest.raises(ValueError, match="locked"):
        apply_element_patch(spec, locked["id"], {"position": {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2}})
    with pytest.raises(ValueError, match="locked"):
        apply_element_patch(spec, locked["id"], {"delete": True})
    # Unlock then delete works.
    unlocked = apply_element_patch(spec, locked["id"], {"locked": False})
    deleted = apply_element_patch(unlocked, locked["id"], {"delete": True})
    assert all(e["id"] != locked["id"] for e in deleted["elements"])


def test_compile_prompt_is_deterministic():
    spec = default_design_spec()
    a = compile_prompt(spec, revision_instructions="tighten KPI")
    b = compile_prompt(spec, revision_instructions="tighten KPI")
    assert a == b
    assert "Target dimensions: 1920×1080" in a
    assert "sales_trend" in a
    assert "synthetic" in a.lower()
    assert "application chrome" in a.lower()
    # Order is stable: objective before inventory before style.
    assert a.index("Dashboard objective:") < a.index("Visual inventory:")
    assert a.index("Visual inventory:") < a.index("Style:")


def test_stale_detection_uses_fingerprint():
    spec = default_design_spec()
    fp = spec_fingerprint(spec)
    assert is_preview_stale(fp, fp) is False
    moved = apply_element_patch(
        spec,
        "kpi_revenue",
        {"position": {"x": 0.1, "y": 0.1, "width": 0.25, "height": 0.15}},
    )
    assert is_preview_stale(spec_fingerprint(moved), fp) is True


def test_blueprint_is_deterministic_and_labels_illustrative():
    spec = default_design_spec()
    a = build_blueprint_markdown(spec)
    b = build_blueprint_markdown(spec)
    assert a == b
    assert "Concept mockup · illustrative data" in a
    assert "No Power BI report or model writes" in a
    assert "sales_trend" in a


def test_canvas_store_round_trip_and_isolation(tmp_path):
    store = CanvasDesignStore(tmp_path)
    assert store.load_design("file-a") is None
    saved = store.save_design("file-a", default_design_spec())
    assert saved["ok"] is True
    assert "canvas/file-a/design.json" in saved["path"].replace("\\", "/")
    loaded = store.load_design("file-a")
    assert loaded is not None
    assert loaded["schema_version"] == CANVAS_SCHEMA_VERSION
    assert loaded["design_id"] == "design-001"
    assert store.load_design("file-b") is None

    versions = [
        {
            "id": "v1",
            "status": "ready",
            "fingerprint": saved["fingerprint"],
            "prompt": compile_prompt(loaded),
            "image_asset_id": None,
            "provider": None,
            "model": None,
        }
    ]
    v_saved = store.save_versions("file-a", versions)
    assert v_saved["count"] == 1
    assert store.load_versions("file-a")[0]["id"] == "v1"
    assert store.load_versions("file-b") == []


def test_canvas_store_caps_versions(tmp_path):
    store = CanvasDesignStore(tmp_path, max_versions=5)
    versions = [{"id": f"v{i}"} for i in range(12)]
    result = store.save_versions("f", versions)
    assert result["count"] == 5
    assert store.max_versions == 5
    default = CanvasDesignStore(tmp_path)
    assert default.max_versions == MAX_CANVAS_VERSIONS_PER_FILE


def test_canvas_store_assets_round_trip(tmp_path):
    store = CanvasDesignStore(tmp_path)
    written = store.write_asset("contoso-sales", "wireframe-1", b"PNGDATA")
    assert written["ok"] is True
    assert store.read_asset("contoso-sales", "wireframe-1") == b"PNGDATA"
    assert store.read_asset("contoso-sales", "missing") is None
