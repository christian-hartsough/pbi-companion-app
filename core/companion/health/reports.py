"""Deterministic local Model Health report builders (spec §9).

No AI requests. Markdown and JSON are first-class; PDF/CSV can follow.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from .types import CATEGORY_LABELS, AuditSnapshot

ReportType = Literal[
    "executive",
    "full",
    "action_plan",
    "documentation",
    "bloat",
    "history",
]
ExportFormat = Literal["markdown", "json"]

REPORT_LABELS: dict[ReportType, str] = {
    "executive": "Executive Health Summary",
    "full": "Full Audit Report",
    "action_plan": "Maintenance Action Plan",
    "documentation": "Documentation & Organization Inventory",
    "bloat": "Bloat & Dependency Review",
    "history": "Health History Summary",
}


def _header(snapshot: AuditSnapshot, report: ReportType) -> list[str]:
    return [
        f"# {REPORT_LABELS[report]}",
        "",
        f"- Project: {snapshot.project_name} (`{snapshot.project_id}`)",
        f"- Audit: `{snapshot.audit_id}` · {snapshot.timestamp}",
        f"- Scope: {snapshot.scope}",
        f"- Coverage: {snapshot.coverage if snapshot.coverage is not None else 'unknown'}",
        f"- Policy: {snapshot.policy_version}",
        f"- Status: {snapshot.status}",
        "",
    ]


def render_markdown(snapshot: AuditSnapshot, report: ReportType) -> str:
    lines = _header(snapshot, report)
    callouts = snapshot.callouts

    if report in ("executive", "full"):
        score = callouts.health_score_display
        lines += [
            "## Health score",
            "",
            f"**{score if score is not None else 'Withheld'}**"
            + (f" · {callouts.health_band}" if callouts.health_band else ""),
            f"{callouts.coverage_label}",
            f"{callouts.score_delta_label}" if callouts.score_delta_label else "",
            "",
            "## Callouts",
            "",
            f"- Bloat risk: {callouts.bloat_risk_label}",
            f"- Definition coverage: {callouts.definition_coverage_label}",
            f"- Naming consistency: {callouts.naming_consistency_label}",
            f"- Folder organization: {callouts.folder_organization_label}",
            f"- Maintenance issues: {callouts.maintenance_label}",
            "",
            "## Categories",
            "",
        ]
        for cat in snapshot.category_metrics:
            score_txt = f"{cat.score:.0f}" if cat.score is not None else cat.status.replace("_", " ")
            lines.append(f"- **{cat.label}**: {score_txt} — {cat.summary}")
        lines.append("")

    if report in ("executive", "full", "action_plan"):
        lines += ["## Recommended actions", ""]
        if not snapshot.recommendations:
            lines.append("_No supported issues found._")
        else:
            for rec in snapshot.recommendations:
                lines.append(
                    f"{rec.priority}. **{rec.title}** ({CATEGORY_LABELS[rec.category]}) — "
                    f"{rec.reason} · {rec.affected_count} objects · {rec.confidence}"
                )
        lines.append("")

    if report == "full":
        lines += ["## Rule results", ""]
        for rule in snapshot.rule_results:
            lines.append(
                f"- `{rule.rule_id}` [{rule.category}] status={rule.status} "
                f"score={rule.score} passed={rule.passed}/{rule.evaluated}"
            )
        lines += ["", "## Findings", ""]
        for finding in snapshot.findings:
            lines.append(
                f"- `{finding.finding_id}` {finding.severity}/{finding.confidence} "
                f"{finding.object_id}: {finding.reason}"
            )
        lines += ["", "## Methodology", "", snapshot.methodology.get("summary", ""), ""]
        for limit in snapshot.methodology.get("limitations", []):
            lines.append(f"- {limit}")
        lines.append("")

    if report == "documentation":
        lines += ["## Documentation & organization", ""]
        for cat in snapshot.category_metrics:
            if cat.category in ("definitions", "naming", "folders"):
                lines.append(f"### {cat.label}")
                lines.append(cat.summary)
                lines.append("")
        for finding in snapshot.findings:
            if finding.category in ("definitions", "naming", "folders"):
                lines.append(f"- {finding.object_id}: {finding.reason}")
        lines.append("")

    if report == "bloat":
        lines += ["## Bloat & dependency review", ""]
        bloat = next((c for c in snapshot.category_metrics if c.category == "bloat"), None)
        if bloat:
            lines.append(bloat.summary)
            lines.append("")
            for key, value in (bloat.details or {}).items():
                lines.append(f"- {key}: {value}")
        lines += ["", "### Candidate findings", ""]
        for finding in snapshot.findings:
            if finding.category == "bloat":
                lines.append(f"- {finding.object_id}: {finding.reason}")
        lines += ["", "### Limitations", ""]
        for item in snapshot.unavailable_checks:
            lines.append(f"- {item}")
        lines.append("")

    if report == "history":
        lines += ["## Session history", ""]
        for row in snapshot.history:
            score = row.overall_score_display
            lines.append(
                f"- {row.latest_timestamp}: score "
                f"{score if score is not None else '—'} · coverage "
                f"{row.coverage if row.coverage is not None else '—'}"
                + (f" · {row.note}" if row.note else "")
            )
        lines.append("")

    if report == "action_plan":
        lines += ["## Next steps", ""]
        lines.append(
            "Open Health → understand the issues → Ask Rune for help → "
            "approve improvements → watch the health score improve."
        )
        lines.append("")

    lines += [
        "---",
        "Generated locally from the completed audit snapshot. No AI request was made for this export.",
    ]
    return "\n".join(line for line in lines if line is not None)


def render_json(snapshot: AuditSnapshot, report: ReportType) -> str:
    payload: dict[str, Any] = {
        "report_type": report,
        "report_label": REPORT_LABELS[report],
        "audit": snapshot.to_dict(),
    }
    if report == "action_plan":
        payload["recommendations"] = [r.to_dict() for r in snapshot.recommendations]
    elif report == "history":
        payload["history"] = [h.to_dict() for h in snapshot.history]
    elif report == "bloat":
        bloat = next((c for c in snapshot.category_metrics if c.category == "bloat"), None)
        payload["bloat"] = bloat.to_dict() if bloat else None
        payload["findings"] = [f.to_dict() for f in snapshot.findings if f.category == "bloat"]
    elif report == "documentation":
        payload["categories"] = [
            c.to_dict()
            for c in snapshot.category_metrics
            if c.category in ("definitions", "naming", "folders")
        ]
        payload["findings"] = [
            f.to_dict()
            for f in snapshot.findings
            if f.category in ("definitions", "naming", "folders")
        ]
    return json.dumps(payload, indent=2, sort_keys=True)


def export_report(
    snapshot: AuditSnapshot,
    report: ReportType,
    fmt: ExportFormat,
) -> dict[str, str]:
    """Return filename + body for a local download."""
    if report not in REPORT_LABELS:
        raise ValueError(f"Unknown report type: {report}")
    if fmt == "markdown":
        body = render_markdown(snapshot, report)
        ext = "md"
    elif fmt == "json":
        body = render_json(snapshot, report)
        ext = "json"
    else:
        raise ValueError(f"Unsupported export format for this phase: {fmt}")
    filename = f"{snapshot.project_id}-{report}.{ext}"
    return {"filename": filename, "content": body, "format": fmt, "report_type": report}
