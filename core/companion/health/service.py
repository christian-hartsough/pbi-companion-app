"""Model Health service — demo-fed AuditSnapshot for the Health dashboard.

Opening Health never triggers an AI request. Live capability-aware orchestration
can replace the Contoso fixture later without changing the dashboard contract.
"""

from __future__ import annotations

from typing import Any

from .fixture import contoso_demo_snapshot
from .reports import ExportFormat, ReportType, export_report
from .types import ASK_RUNE_PROMPTS, AuditSnapshot


class ModelHealthService:
    """Local, deterministic Model Health payloads for the workbench."""

    def __init__(
        self,
        *,
        session_id: str,
        project_id: str = "contoso-sales",
        project_name: str = "Contoso Sales",
        demo_mode: bool = True,
    ) -> None:
        self.session_id = session_id
        self.project_id = project_id
        self.project_name = project_name
        self.demo_mode = demo_mode
        self._cached: AuditSnapshot | None = None

    def latest_snapshot(self) -> AuditSnapshot:
        if self._cached is None:
            snap = contoso_demo_snapshot(
                session_id=self.session_id,
                project_id=self.project_id,
            )
            snap.project_name = self.project_name
            self._cached = snap
        return self._cached

    def dashboard(self) -> dict[str, Any]:
        """Health → Model Health payload. Metadata only; never calls an LLM."""
        try:
            snap = self.latest_snapshot()
            bloat = next((c for c in snap.category_metrics if c.category == "bloat"), None)
            inventory = (bloat.details or {}).get("inventory") if bloat else {}
            prompts = dict(ASK_RUNE_PROMPTS)
            prompts["dax_safety"] = (
                "Review DAX safety findings in this project (magic numbers, brittle patterns). "
                "Explain risks and propose safer rewrites for my approval. "
                "Do not change expressions without approval."
            )
            return {
                "title": "Model Health",
                "subtitle": "Quality, efficiency and maintainability of your Power BI model.",
                "demo_mode": self.demo_mode,
                "empty": False,
                "freshness": {
                    "label": "Completed",
                    "timestamp": snap.timestamp,
                    "scope": snap.scope,
                    "status": snap.status,
                    "fingerprint": snap.metadata_fingerprint,
                },
                "inventory": {
                    "tables": inventory.get("tables", 6),
                    "columns": inventory.get("columns", 42),
                    "measures": inventory.get("measures", 28),
                    "relationships": inventory.get("relationships", 8),
                    # Metadata-only Contoso demo: do not invent a storage footprint.
                    "size_label": "Not available",
                },
                "trend": [
                    {"label": "S1", "score": 62},
                    {"label": "S2", "score": 68},
                    {"label": "S3", "score": 74},
                    {"label": "S4", "score": 80},
                    {"label": "S5", "score": 83},
                ],
                "findings": {
                    "helpers": {
                        "rune_can_fix": (
                            "Non-breaking. Rune applies these as one approved batch with a checkpoint."
                        ),
                        "needs_review": (
                            "Rune drafts the change; you approve each one because meaning or names change."
                        ),
                    },
                    "rune_can_fix": [
                        {
                            "id": "fmt-01",
                            "count": 11,
                            "title": "Missing format strings",
                            "rule_id": "FMT-01",
                            "reason": "Visuals show raw decimals; users guess units.",
                            "examples": ["[Margin %]", "[AOV]", "[Units Sold]", "+8 more"],
                            "include_default": True,
                            "cta_label": "Include in pass",
                        },
                        {
                            "id": "vis-02",
                            "count": 8,
                            "title": "Key / ID columns still visible",
                            "rule_id": "VIS-02",
                            "reason": "Surrogate keys clutter field lists without helping analysts.",
                            "examples": [
                                "FactSales[SalesKey]",
                                "DimProduct[ProductKey]",
                                "+6 more",
                            ],
                            "include_default": True,
                            "cta_label": "Include in pass",
                        },
                        {
                            "id": "doc-03",
                            "count": 9,
                            "title": "Missing business descriptions",
                            "rule_id": "DOC-03",
                            "reason": "Business-facing measures lack persisted descriptions.",
                            "examples": ["[Sales Amount]", "[YoY Growth]", "[GM%]", "+6 more"],
                            "include_default": True,
                            "cta_label": "Include in pass",
                        },
                        {
                            "id": "fld-04",
                            "count": 6,
                            "title": "Measures without display folders",
                            "rule_id": "FLD-04",
                            "reason": "Eligible measures sit at the root with no folder assignment.",
                            "examples": ["[YoY Growth]", "[AOV]", "+4 more"],
                            "include_default": True,
                            "cta_label": "Include in pass",
                        },
                    ],
                    "needs_review": [
                        {
                            "id": "doc-01",
                            "count": 12,
                            "title": "Business measures undocumented",
                            "rule_id": "DOC-01",
                            "reason": "Used on 5+ visuals each, no description.",
                            "examples": ["[Sales Base]", "[Net Margin]", "[Comp Sales]", "+9"],
                            "cta_label": "Draft descriptions",
                            "cta_prompt": (
                                "Draft business descriptions for undocumented Contoso measures "
                                "flagged by DOC-01 ([Sales Base], [Net Margin], [Comp Sales], and related). "
                                "Use available model evidence, flag assumptions, and show proposed edits "
                                "for my approval — do not write yet."
                            ),
                        },
                        {
                            "id": "dax-09",
                            "count": 14,
                            "title": "Hard-coded values in DAX",
                            "rule_id": "DAX-09",
                            "reason": "Literal dates and thresholds silently go stale.",
                            "examples": [
                                "DATE(2025,1,1) in [YTD Plan]",
                                "0.35 in [Margin Gate]",
                                "+12",
                            ],
                            "cta_label": "Propose parameters",
                            "cta_prompt": (
                                "Propose parameters (or measures) to replace hard-coded DAX literals "
                                "flagged by DAX-09 in Contoso ([YTD Plan], [Margin Gate], and related). "
                                "Show before/after and wait for approval."
                            ),
                        },
                        {
                            "id": "perf-03",
                            "count": 4,
                            "title": "Calc columns better as measures",
                            "rule_id": "PERF-03",
                            "reason": "Stored per row; only ever aggregated.",
                            "examples": [
                                "fact_Sales[Line Margin]",
                                "fact_Sales[Disc Amt]",
                                "+2",
                            ],
                            "cta_label": "Show rewrite",
                            "cta_prompt": (
                                "Show a measure rewrite for Contoso calculated columns flagged by PERF-03 "
                                "(fact_Sales[Line Margin], fact_Sales[Disc Amt], and related). "
                                "Explain tradeoffs and wait for approval."
                            ),
                        },
                        {
                            "id": "nam-01",
                            "count": 13,
                            "title": "Naming drift",
                            "rule_id": "NAM-01",
                            "reason": "41 downstream references would change.",
                            "examples": ["sales_amt", "Kpi Score", "Units LY", "+10"],
                            "cta_label": "Plan renames",
                            "cta_prompt": (
                                "Plan renames for Contoso naming drift flagged by NAM-01 "
                                "(sales_amt, Kpi Score, Units LY, and related). "
                                "Check collisions and downstream references; show a safe rename plan "
                                "for approval."
                            ),
                        },
                    ],
                },
                "clean_pass": {
                    "title": "Clean pass 1",
                    "edits": 34,
                    "deletes": 0,
                    "summary": "I can clear 34 safe findings in one pass. Here's the plan.",
                    "items": [
                        "Set 11 missing format strings",
                        "Hide 8 key / ID columns",
                        "Draft 9 business descriptions",
                        "Assign 6 display folders",
                    ],
                },
                # Diagnostic card only — not part of DEFAULT_CATEGORY_WEIGHTS / overall score.
                "diagnostics": [
                    {
                        "id": "dax_safety",
                        "label": "DAX Safety",
                        "score": 78,
                        "finding": "Magic numbers in DAX",
                        "scored": False,
                        "note": "Diagnostic only — not in the weighted health score",
                        "ask_rune_prompt": prompts["dax_safety"],
                    }
                ],
                "audit": snap.to_dict(),
                "ask_rune_prompts": prompts,
                # Whole-model overview for the top-right Export Report pill.
                "report_types": [
                    {"id": "executive", "label": "Executive Health Summary"},
                    {"id": "full", "label": "Full Audit Report"},
                    {"id": "action_plan", "label": "Maintenance Action Plan"},
                    {"id": "history", "label": "Health History Summary"},
                ],
                "export_formats": [
                    {"id": "markdown", "label": "Markdown"},
                    {"id": "json", "label": "JSON"},
                ],
                # Category-scoped Report Center (under Health Trend) — mirrors top chips.
                "report_center": {
                    "title": "Report Center",
                    "helper": (
                        "Category-scoped Markdown from the completed audit. "
                        "Top-right Export Report stays the whole-model overview. "
                        "PDF/CSV not wired yet."
                    ),
                    "items": [
                        {
                            "category": "bloat",
                            "label": "Bloat & efficiency",
                            "report_id": "category-bloat",
                            "format": "markdown",
                            "bridge_report": "bloat",
                        },
                        {
                            "category": "definitions",
                            "label": "Definitions & docs",
                            "report_id": "category-definitions",
                            "format": "markdown",
                        },
                        {
                            "category": "maintenance",
                            "label": "Maintenance",
                            "report_id": "category-maintenance",
                            "format": "markdown",
                        },
                        {
                            "category": "naming",
                            "label": "Naming consistency",
                            "report_id": "category-naming",
                            "format": "markdown",
                        },
                        {
                            "category": "folders",
                            "label": "Folder organization",
                            "report_id": "category-folders",
                            "format": "markdown",
                        },
                        {
                            "category": "dax_safety",
                            "label": "DAX Safety",
                            "report_id": "category-dax-safety",
                            "format": "markdown",
                            "note": "Diagnostic only",
                            "scored": False,
                        },
                    ],
                },
                "known_exclusions": list(snap.unavailable_checks) + [
                    "DAX Safety is diagnostic-only and is not folded into the weighted score",
                ],
            }
        except Exception:
            return {
                "title": "Model Health",
                "empty": True,
                "empty_message": "Model health is unavailable right now.",
                "error": "model_health_unavailable",
            }

    def export(self, report_type: str, fmt: str) -> dict[str, Any]:
        try:
            snap = self.latest_snapshot()
            result = export_report(snap, report_type, fmt)  # type: ignore[arg-type]
            return {"ok": True, **result}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:200]}
