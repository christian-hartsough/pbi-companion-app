"""Durable Canvas design specs per connected file (Canvas stage).

Layout under the app data root (same root as audit/snapshots/history):

    {data_root}/canvas/{file_key}/design.json
    {data_root}/canvas/{file_key}/versions.json
    {data_root}/canvas/{file_key}/assets/{asset_id}.bin

`file_key` is the workspace / connected-file id. Keys are slug-sanitized so a
path segment cannot escape the canvas folder.

Limits:
- At most ``MAX_CANVAS_VERSIONS_PER_FILE`` (50) generation versions per file.
- Image binaries live under ``assets/`` — never inside the JSON design record.
- Contoso demo seed is **not** written here — the UI seeds only when empty.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .history_store import sanitize_file_key

MAX_CANVAS_VERSIONS_PER_FILE = 50
CANVAS_SCHEMA_VERSION = 1

_HEX = re.compile(r"^#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})$")

ELEMENT_TYPES = frozenset({
    "kpi_card",
    "line_chart",
    "column_chart",
    "bar_chart",
    "area_chart",
    "combo_chart",
    "donut_chart",
    "table",
    "matrix",
    "slicer",
    "text_insight",
    "image_logo",
    "navigation",
    "container",
})

DENSITY_VALUES = frozenset({"compact", "balanced", "spacious"})
THEME_VALUES = frozenset({"dark", "light", "custom"})
CREATIVE_FREEDOM = frozenset({"strict", "balanced", "experimental"})
DATA_POLICIES = frozenset({"synthetic_only", "model_aware_synthetic"})


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def normalize_position(pos: dict[str, Any] | None) -> dict[str, float] | None:
    """Normalize a position box to 0–1 bounds; return None when unset."""
    if pos is None:
        return None
    if not isinstance(pos, dict):
        raise ValueError("position must be an object or null")
    required = ("x", "y", "width", "height")
    if any(k not in pos for k in required):
        raise ValueError("position requires x, y, width, height")
    x = _clamp01(pos["x"])
    y = _clamp01(pos["y"])
    width = max(0.02, _clamp01(pos["width"]))
    height = max(0.02, _clamp01(pos["height"]))
    if x + width > 1.0:
        x = max(0.0, 1.0 - width)
    if y + height > 1.0:
        y = max(0.0, 1.0 - height)
    return {"x": round(x, 6), "y": round(y, 6), "width": round(width, 6), "height": round(height, 6)}


def default_design_spec(*, design_id: str = "design-001", title: str = "Sales Performance") -> dict[str, Any]:
    """Contoso-shaped default design (illustrative; not written until the user saves)."""
    return {
        "schema_version": CANVAS_SCHEMA_VERSION,
        "design_id": design_id,
        "model_id": None,
        "dashboard": {
            "title": title,
            "audience": "executive",
            "objective": "Monitor revenue and profitability",
            "additional_instructions": "",
            "business_subject": "Contoso sales",
        },
        "canvas": {
            "width": 1920,
            "height": 1080,
            "density": "balanced",
            "grid_enabled": True,
            "snap_to_grid": True,
            "grid_size": 0.05,
            "orientation": "landscape",
            "margins": 0.04,
            "spacing": 0.02,
            "layout_template": "executive",
            "navigation_placement": "top",
        },
        "style": {
            "theme": "dark",
            "palette": ["#33E6FF", "#1AA6B8", "#8B9AAB"],
            "font": "Segoe UI",
            "corner_radius": 6,
            "background": "panel",
            "borders": True,
            "shadows": False,
            "chart_label_density": "balanced",
            "branding": "",
        },
        "elements": [
            {
                "id": "kpi_revenue",
                "type": "kpi_card",
                "title": "Revenue",
                "purpose": "Headline revenue KPI",
                "measure_refs": ["Sales Amount"],
                "dimension_refs": [],
                "position": {"x": 0.04, "y": 0.08, "width": 0.28, "height": 0.16},
                "locked": False,
                "priority": 1,
            },
            {
                "id": "sales_trend",
                "type": "line_chart",
                "title": "Monthly Sales Trend",
                "purpose": "Show revenue movement over time",
                "measure_refs": ["Sales Amount"],
                "dimension_refs": ["Month"],
                "position": {"x": 0.04, "y": 0.28, "width": 0.60, "height": 0.40},
                "locked": True,
                "priority": 2,
            },
            {
                "id": "product_mix",
                "type": "donut_chart",
                "title": "Product Mix",
                "purpose": "Share by product category",
                "measure_refs": ["Sales Amount"],
                "dimension_refs": ["Product Category"],
                "position": {"x": 0.68, "y": 0.28, "width": 0.28, "height": 0.40},
                "locked": False,
                "priority": 3,
            },
        ],
        "reference_ids": [],
        "generation": {
            "creative_freedom": "balanced",
            "data_policy": "synthetic_only",
        },
    }


def validate_design_spec(raw: Any) -> dict[str, Any]:
    """Validate and normalize a design specification. Raises ValueError on failure."""
    if not isinstance(raw, dict):
        raise ValueError("design spec must be an object")
    schema_version = int(raw.get("schema_version") or 0)
    if schema_version != CANVAS_SCHEMA_VERSION:
        raise ValueError(f"unsupported schema_version {schema_version!r}")

    design_id = str(raw.get("design_id") or "").strip()
    if not design_id:
        raise ValueError("design_id is required")

    dashboard_in = raw.get("dashboard") if isinstance(raw.get("dashboard"), dict) else {}
    canvas_in = raw.get("canvas") if isinstance(raw.get("canvas"), dict) else {}
    style_in = raw.get("style") if isinstance(raw.get("style"), dict) else {}
    generation_in = raw.get("generation") if isinstance(raw.get("generation"), dict) else {}
    elements_in = raw.get("elements") if isinstance(raw.get("elements"), list) else []

    width = int(canvas_in.get("width") or 1920)
    height = int(canvas_in.get("height") or 1080)
    if width < 320 or height < 240:
        raise ValueError("canvas dimensions must be at least 320×240")

    density = str(canvas_in.get("density") or "balanced")
    if density not in DENSITY_VALUES:
        raise ValueError(f"unsupported density {density!r}")

    theme = str(style_in.get("theme") or "dark")
    if theme not in THEME_VALUES:
        raise ValueError(f"unsupported theme {theme!r}")

    palette_raw = style_in.get("palette") if isinstance(style_in.get("palette"), list) else []
    palette: list[str] = []
    for color in palette_raw:
        c = str(color).strip()
        if not _HEX.match(c):
            raise ValueError(f"invalid HEX color {c!r}")
        palette.append(c.upper() if len(c) == 7 else c)

    creative = str(generation_in.get("creative_freedom") or "balanced")
    if creative not in CREATIVE_FREEDOM:
        raise ValueError(f"unsupported creative_freedom {creative!r}")
    data_policy = str(generation_in.get("data_policy") or "synthetic_only")
    if data_policy not in DATA_POLICIES:
        raise ValueError(f"unsupported data_policy {data_policy!r}")

    seen_ids: set[str] = set()
    elements: list[dict[str, Any]] = []
    for item in elements_in:
        if not isinstance(item, dict):
            raise ValueError("each element must be an object")
        eid = str(item.get("id") or "").strip()
        if not eid:
            raise ValueError("element id is required")
        if eid in seen_ids:
            raise ValueError(f"duplicate element id {eid!r}")
        seen_ids.add(eid)
        etype = str(item.get("type") or "").strip()
        if etype not in ELEMENT_TYPES:
            raise ValueError(f"unsupported element type {etype!r}")
        locked = bool(item.get("locked"))
        position = normalize_position(item.get("position"))
        elements.append({
            "id": eid,
            "type": etype,
            "title": str(item.get("title") or eid),
            "purpose": str(item.get("purpose") or ""),
            "measure_refs": [str(m) for m in (item.get("measure_refs") or []) if str(m).strip()],
            "dimension_refs": [str(d) for d in (item.get("dimension_refs") or []) if str(d).strip()],
            "position": position,
            "locked": locked,
            "priority": int(item.get("priority") or 0),
            "comparison_period": str(item.get("comparison_period") or ""),
        })

    return {
        "schema_version": CANVAS_SCHEMA_VERSION,
        "design_id": design_id,
        "model_id": raw.get("model_id"),
        "dashboard": {
            "title": str(dashboard_in.get("title") or "Untitled dashboard"),
            "audience": str(dashboard_in.get("audience") or ""),
            "objective": str(dashboard_in.get("objective") or ""),
            "additional_instructions": str(dashboard_in.get("additional_instructions") or ""),
            "business_subject": str(dashboard_in.get("business_subject") or ""),
        },
        "canvas": {
            "width": width,
            "height": height,
            "density": density,
            "grid_enabled": bool(canvas_in.get("grid_enabled", True)),
            "snap_to_grid": bool(canvas_in.get("snap_to_grid", True)),
            "grid_size": float(canvas_in.get("grid_size") or 0.05),
            "orientation": str(canvas_in.get("orientation") or "landscape"),
            "margins": float(canvas_in.get("margins") or 0.04),
            "spacing": float(canvas_in.get("spacing") or 0.02),
            "layout_template": str(canvas_in.get("layout_template") or ""),
            "navigation_placement": str(canvas_in.get("navigation_placement") or "top"),
        },
        "style": {
            "theme": theme,
            "palette": palette or ["#33E6FF", "#1AA6B8", "#8B9AAB"],
            "font": str(style_in.get("font") or "Segoe UI"),
            "corner_radius": int(style_in.get("corner_radius") or 6),
            "background": str(style_in.get("background") or "panel"),
            "borders": bool(style_in.get("borders", True)),
            "shadows": bool(style_in.get("shadows", False)),
            "chart_label_density": str(style_in.get("chart_label_density") or "balanced"),
            "branding": str(style_in.get("branding") or ""),
        },
        "elements": elements,
        "reference_ids": [str(r) for r in (raw.get("reference_ids") or []) if str(r).strip()],
        "generation": {
            "creative_freedom": creative,
            "data_policy": data_policy,
        },
    }


def apply_element_patch(
    spec: dict[str, Any],
    element_id: str,
    patch: dict[str, Any],
    *,
    respect_locks: bool = True,
) -> dict[str, Any]:
    """Apply a patch to one element. Locked elements refuse move/delete when respect_locks."""
    validated = validate_design_spec(spec)
    elements = list(validated["elements"])
    idx = next((i for i, e in enumerate(elements) if e["id"] == element_id), -1)
    if idx < 0:
        raise ValueError(f"unknown element {element_id!r}")
    current = dict(elements[idx])
    if respect_locks and current.get("locked"):
        if "position" in patch or patch.get("delete") is True:
            raise ValueError(f"element {element_id!r} is locked")
    if patch.get("delete") is True:
        elements.pop(idx)
        validated["elements"] = elements
        return validated
    if "position" in patch:
        current["position"] = normalize_position(patch["position"])
    if "title" in patch:
        current["title"] = str(patch["title"])
    if "locked" in patch:
        current["locked"] = bool(patch["locked"])
    if "type" in patch:
        etype = str(patch["type"])
        if etype not in ELEMENT_TYPES:
            raise ValueError(f"unsupported element type {etype!r}")
        current["type"] = etype
    elements[idx] = current
    validated["elements"] = elements
    return validated


def is_preview_stale(spec_fingerprint: str, version_fingerprint: str | None) -> bool:
    """True when the displayed version was generated from a different spec snapshot."""
    if not version_fingerprint:
        return False
    return spec_fingerprint != version_fingerprint


def spec_fingerprint(spec: dict[str, Any]) -> str:
    """Stable fingerprint of the design for stale detection (no timestamps)."""
    normalized = validate_design_spec(spec)
    blob = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    # Lightweight deterministic hash without importing hashlib just for tests:
    # FNV-1a 64-bit.
    h = 14695981039346656037
    for b in blob.encode("utf-8"):
        h ^= b
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def compile_prompt(spec: dict[str, Any], *, revision_instructions: str = "") -> str:
    """Deterministic image-generation prompt from a validated design specification."""
    s = validate_design_spec(spec)
    d = s["dashboard"]
    c = s["canvas"]
    st = s["style"]
    g = s["generation"]
    lines: list[str] = []
    lines.append(f"Dashboard objective: {d['objective'] or '(unspecified)'}.")
    lines.append(f"Audience: {d['audience'] or '(unspecified)'}.")
    lines.append(f"Title: {d['title']}.")
    if d.get("business_subject"):
        lines.append(f"Business subject: {d['business_subject']}.")
    lines.append(f"Target dimensions: {c['width']}×{c['height']} ({c['orientation']}), density {c['density']}.")
    locked = [e for e in s["elements"] if e.get("locked") and e.get("position")]
    if locked:
        lines.append("Locked layout constraints (preserve positions):")
        for e in locked:
            p = e["position"]
            lines.append(
                f"- {e['id']} ({e['type']}) @ x={p['x']:.3f} y={p['y']:.3f} "
                f"w={p['width']:.3f} h={p['height']:.3f}: {e['title']}"
            )
    lines.append("Visual inventory:")
    if not s["elements"]:
        lines.append("- (none placed; infer a clean executive layout from the brief)")
    for e in s["elements"]:
        measures = ", ".join(e["measure_refs"]) or "(unspecified)"
        dims = ", ".join(e["dimension_refs"]) or "(unspecified)"
        pos = e["position"]
        pos_s = (
            f"x={pos['x']:.3f} y={pos['y']:.3f} w={pos['width']:.3f} h={pos['height']:.3f}"
            if pos
            else "unplaced"
        )
        lines.append(
            f"- {e['id']}: {e['type']} “{e['title']}” purpose={e['purpose'] or 'n/a'}; "
            f"measures=[{measures}]; dimensions=[{dims}]; position={pos_s}; "
            f"locked={bool(e['locked'])}"
        )
    lines.append(
        f"Style: theme={st['theme']}; palette={','.join(st['palette'])}; "
        f"font={st['font']}; corner_radius={st['corner_radius']}; "
        f"borders={st['borders']}; shadows={st['shadows']}."
    )
    if st.get("branding"):
        lines.append(f"Branding notes: {st['branding']}.")
    if s["reference_ids"]:
        lines.append(f"Reference image ids: {', '.join(s['reference_ids'])}.")
    else:
        lines.append("Reference image ids: (none).")
    rev = (revision_instructions or "").strip()
    lines.append(f"Revision scope: {rev or 'full dashboard concept from current specification'}.")
    lines.append(
        f"Data policy: {g['data_policy']} — use synthetic illustrative values only; "
        "never imply live or confidential data."
    )
    lines.append(f"Creative freedom: {g['creative_freedom']}.")
    if d.get("additional_instructions"):
        lines.append(f"Additional instructions: {d['additional_instructions']}")
    lines.append(
        "Output the dashboard visual itself only — no application chrome, window frames, "
        "or IDE UI. Label concept as illustrative."
    )
    return "\n".join(lines)


def build_blueprint_markdown(spec: dict[str, Any]) -> str:
    """Deterministic Blueprint build sheet from structured fields only."""
    s = validate_design_spec(spec)
    d = s["dashboard"]
    c = s["canvas"]
    st = s["style"]
    lines = [
        f"# Blueprint — {d['title']}",
        "",
        "> Concept mockup · illustrative data. No Power BI report or model writes.",
        "",
        "## Objective",
        d["objective"] or "(unspecified)",
        "",
        f"**Audience:** {d['audience'] or '(unspecified)'}  ",
        f"**Subject:** {d.get('business_subject') or '(unspecified)'}",
        "",
        "## Page",
        f"- Dimensions: {c['width']} × {c['height']} ({c['orientation']})",
        f"- Density: {c['density']}",
        f"- Grid: {'on' if c['grid_enabled'] else 'off'} (snap={'on' if c['snap_to_grid'] else 'off'})",
        f"- Template: {c.get('layout_template') or '(none)'}",
        f"- Navigation: {c.get('navigation_placement') or '(unspecified)'}",
        "",
        "## Style",
        f"- Theme: {st['theme']}",
        f"- Palette: {', '.join(st['palette'])}",
        f"- Font: {st['font']}",
        f"- Corner radius: {st['corner_radius']}",
        "",
        "## Visual inventory",
        "",
        "| ID | Type | Title | Position | Measures | Dimensions | Locked | Notes |",
        "|---|---|---|---|---|---|---|---|",
    ]
    unresolved: list[str] = []
    for e in s["elements"]:
        pos = e["position"]
        pos_s = (
            f"{pos['x']:.2f},{pos['y']:.2f} {pos['width']:.2f}×{pos['height']:.2f}"
            if pos
            else "unplaced"
        )
        measures = ", ".join(e["measure_refs"]) or "—"
        dims = ", ".join(e["dimension_refs"]) or "—"
        note = e["purpose"] or ""
        if not e["measure_refs"] and e["type"] not in {"text_insight", "image_logo", "navigation", "container", "slicer"}:
            unresolved.append(e["id"])
            note = (note + "; unresolved measures").strip("; ")
        lines.append(
            f"| `{e['id']}` | {e['type']} | {e['title']} | {pos_s} | {measures} | {dims} | "
            f"{'yes' if e['locked'] else 'no'} | {note or '—'} |"
        )
    lines.extend(["", "## Implementation notes", ""])
    lines.append("- Generated visuals and metrics are **not** validated against live data.")
    lines.append("- Positions come from the local blockout / design spec, not OCR of a mockup image.")
    if unresolved:
        lines.append(f"- Unresolved model references on: {', '.join(unresolved)}.")
    else:
        lines.append("- No unresolved measure slots flagged from the structured inventory.")
    lines.append("- Do not write to the connected Power BI model or report files from Canvas.")
    lines.append("")
    return "\n".join(lines)


class CanvasDesignStore:
    """Load / replace the design specification and version index for one file."""

    def __init__(
        self,
        root: Path | str,
        *,
        max_versions: int = MAX_CANVAS_VERSIONS_PER_FILE,
    ) -> None:
        self.root = Path(root)
        self.max_versions = max_versions
        self.root.mkdir(parents=True, exist_ok=True)

    def dir_for(self, file_key: str) -> Path:
        key = sanitize_file_key(file_key)
        path = self.root / "canvas" / key
        path.mkdir(parents=True, exist_ok=True)
        return path

    def design_path(self, file_key: str) -> Path:
        return self.dir_for(file_key) / "design.json"

    def versions_path(self, file_key: str) -> Path:
        return self.dir_for(file_key) / "versions.json"

    def assets_dir(self, file_key: str) -> Path:
        path = self.dir_for(file_key) / "assets"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def load_design(self, file_key: str) -> dict[str, Any] | None:
        path = self.design_path(file_key)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        try:
            return validate_design_spec(payload.get("spec") if "spec" in payload else payload)
        except ValueError:
            return None

    def save_design(self, file_key: str, spec: dict[str, Any], *, meta: dict[str, Any] | None = None) -> dict[str, Any]:
        key = sanitize_file_key(file_key)
        validated = validate_design_spec(spec)
        path = self.design_path(key)
        payload = {
            "schema_version": CANVAS_SCHEMA_VERSION,
            "file_key": key,
            "fingerprint": spec_fingerprint(validated),
            "spec": validated,
            "meta": meta if isinstance(meta, dict) else {},
        }
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        return {
            "ok": True,
            "file_key": key,
            "path": str(path),
            "fingerprint": payload["fingerprint"],
            "design_id": validated["design_id"],
        }

    def load_versions(self, file_key: str) -> list[dict[str, Any]]:
        path = self.versions_path(file_key)
        if not path.is_file():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(payload, dict):
            return []
        versions = payload.get("versions")
        if not isinstance(versions, list):
            return []
        return [v for v in versions if isinstance(v, dict)]

    def save_versions(self, file_key: str, versions: list[dict[str, Any]]) -> dict[str, Any]:
        key = sanitize_file_key(file_key)
        cleaned = [v for v in versions if isinstance(v, dict)]
        if len(cleaned) > self.max_versions:
            cleaned = cleaned[: self.max_versions]
        path = self.versions_path(key)
        payload = {
            "schema_version": CANVAS_SCHEMA_VERSION,
            "file_key": key,
            "versions": cleaned,
        }
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        return {
            "ok": True,
            "file_key": key,
            "count": len(cleaned),
            "path": str(path),
            "max_versions": self.max_versions,
        }

    def write_asset(self, file_key: str, asset_id: str, data: bytes) -> dict[str, Any]:
        key = sanitize_file_key(file_key)
        safe_id = re.sub(r"[^a-zA-Z0-9._-]+", "-", (asset_id or "").strip())[:80] or "asset"
        path = self.assets_dir(key) / f"{safe_id}.bin"
        path.write_bytes(data)
        return {"ok": True, "file_key": key, "asset_id": safe_id, "path": str(path), "bytes": len(data)}

    def read_asset(self, file_key: str, asset_id: str) -> bytes | None:
        key = sanitize_file_key(file_key)
        safe_id = re.sub(r"[^a-zA-Z0-9._-]+", "-", (asset_id or "").strip())[:80] or "asset"
        path = self.assets_dir(key) / f"{safe_id}.bin"
        if not path.is_file():
            return None
        return path.read_bytes()
