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
                "who_acts": {
                    "rune_can_act": [
                        {"title": "Set or fix format strings", "detail": "11 measures"},
                        {"title": "Hide key and ID columns", "detail": "Safe visibility"},
                        {"title": "Draft missing descriptions", "detail": "Preview for approval"},
                    ],
                    "needs_decision": [
                        {"title": "Rename tables/columns", "detail": "Downstream consumers"},
                        {"title": "Delete unused objects", "detail": "External use unknown"},
                        {"title": "Business-definition decisions", "detail": "Glossary judgment"},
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
                "report_types": [
                    {"id": "executive", "label": "Executive Health Summary"},
                    {"id": "full", "label": "Full Audit Report"},
                    {"id": "action_plan", "label": "Maintenance Action Plan"},
                    {"id": "documentation", "label": "Documentation & Organization Inventory"},
                    {"id": "bloat", "label": "Bloat & Dependency Review"},
                    {"id": "history", "label": "Health History Summary"},
                ],
                "export_formats": [
                    {"id": "markdown", "label": "Markdown"},
                    {"id": "json", "label": "JSON"},
                ],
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
