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
            return {
                "title": "Model Health",
                "subtitle": (
                    "Open Health → understand the issues → Ask Rune for help → "
                    "approve improvements → watch the score improve."
                ),
                "demo_mode": self.demo_mode,
                "empty": False,
                "freshness": {
                    "label": "Completed",
                    "timestamp": snap.timestamp,
                    "scope": snap.scope,
                    "status": snap.status,
                    "fingerprint": snap.metadata_fingerprint,
                },
                "audit": snap.to_dict(),
                "ask_rune_prompts": dict(ASK_RUNE_PROMPTS),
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
                "known_exclusions": list(snap.unavailable_checks),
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
