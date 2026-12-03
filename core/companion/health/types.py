"""Model Health audit contracts (spec §10).

Missing evidence stays None / unavailable — never substituted with zero for scoring.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CategoryId = Literal[
    "bloat",
    "definitions",
    "maintenance",
    "naming",
    "folders",
]

AuditStatus = Literal["complete", "partial", "stale", "refreshing", "unavailable"]
Availability = Literal["measured", "partial", "not_available", "not_configured", "not_applicable"]
BloatRiskBand = Literal["low", "moderate", "high"]
Severity = Literal["critical", "high", "medium", "low"]
Confidence = Literal["confirmed", "candidate", "heuristic"]

# Default category weights (spec §4). Configurable in code; no settings UI required.
DEFAULT_CATEGORY_WEIGHTS: dict[CategoryId, float] = {
    "bloat": 0.25,
    "definitions": 0.25,
    "maintenance": 0.20,
    "naming": 0.15,
    "folders": 0.15,
}

CATEGORY_LABELS: dict[CategoryId, str] = {
    "bloat": "Bloat & efficiency",
    "definitions": "Definitions & documentation",
    "maintenance": "Maintenance & integrity",
    "naming": "Naming consistency",
    "folders": "Folder organization",
}

# Spec Ask Rune prompts — user click authorizes; never auto-sent on Health entry.
ASK_RUNE_PROMPTS: dict[CategoryId, str] = {
    "bloat": (
        "Review the bloat findings in this project. Identify safe cleanup opportunities, "
        "explain reference and external-consumer risks, and propose a prioritized plan. "
        "Do not delete or consolidate anything without my approval."
    ),
    "definitions": (
        "Help improve documentation coverage. Review the missing or placeholder definitions, "
        "prioritize business-facing measures, and draft business and technical descriptions "
        "using available evidence. Flag assumptions and show proposed edits for approval."
    ),
    "maintenance": (
        "Review maintenance and integrity findings, starting with confirmed high-impact issues. "
        "Explain the risks, propose fixes or validation steps, and preview changes before applying anything."
    ),
    "naming": (
        "Review naming violations against our active Standards. Propose consistent names, "
        "check collisions and dependencies, and show a safe rename plan for approval. "
        "If rules are missing, help me establish them first."
    ),
    "folders": (
        "Review folder organization. Suggest logical display-folder groupings, identify "
        "unorganized objects and inconsistent folder names, and prepare a folder assignment "
        "plan for my approval."
    ),
}

POLICY_VERSION = "model-health-policy-v1"
COVERAGE_SCORE_THRESHOLD = 0.70


@dataclass
class RuleResult:
    rule_id: str
    category: CategoryId
    criteria_version: str
    status: Availability
    applicable: int | None = None
    evaluated: int | None = None
    passed: int | None = None
    failed: int | None = None
    exempt: int | None = None
    unknown: int | None = None
    score: float | None = None
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Finding:
    finding_id: str
    audit_id: str
    rule_id: str
    object_id: str
    category: CategoryId
    severity: Severity
    confidence: Confidence
    reason: str
    evidence: str | None = None
    scope_limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Recommendation:
    recommendation_id: str
    audit_id: str
    category: CategoryId
    finding_ids: list[str]
    title: str
    reason: str
    affected_count: int
    priority: int
    severity: Severity
    confidence: Confidence
    risk: str
    suggested_next_action: str | None = None
    measurable_improvement: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CategoryMetrics:
    category: CategoryId
    label: str
    weight: float
    status: Availability
    score: float | None = None
    coverage: float | None = None
    summary: str = ""
    progress_label: str | None = None
    passed: int | None = None
    evaluated: int | None = None
    issue_count: int | None = None
    ask_rune_prompt: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HealthCallouts:
    health_score: float | None
    health_score_display: int | None
    health_band: str | None
    coverage: float | None
    coverage_label: str
    score_delta: float | None
    score_delta_label: str
    bloat_risk: BloatRiskBand | None
    bloat_risk_label: str
    potential_unused: int | None
    duplicate_groups: int | None
    definition_coverage: float | None
    definition_coverage_label: str
    definition_documented: int | None
    definition_eligible: int | None
    naming_consistency: float | None
    naming_consistency_label: str
    naming_passed: int | None
    naming_evaluated: int | None
    folder_organization: float | None
    folder_organization_label: str
    folder_passed: int | None
    folder_evaluated: int | None
    maintenance_confirmed: int | None
    maintenance_critical: int | None
    maintenance_candidates: int | None
    maintenance_label: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SessionHealthSummary:
    project_id: str
    session_id: str
    first_audit_id: str
    latest_audit_id: str
    first_timestamp: str
    latest_timestamp: str
    policy_version: str
    scope: str
    coverage: float | None
    overall_score: float | None
    overall_score_display: int | None
    category_scores: dict[str, float | None]
    metrics: dict[str, Any] = field(default_factory=dict)
    comparable: bool = True
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditSnapshot:
    audit_id: str
    project_id: str
    project_name: str
    metadata_fingerprint: str
    timestamp: str
    session_id: str
    scope: str
    capabilities: list[str]
    policy_version: str
    status: AuditStatus
    score: float | None
    score_display: int | None
    coverage: float | None
    category_metrics: list[CategoryMetrics]
    callouts: HealthCallouts
    rule_results: list[RuleResult] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    unavailable_checks: list[str] = field(default_factory=list)
    history: list[SessionHealthSummary] = field(default_factory=list)
    methodology: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "project_id": self.project_id,
            "project_name": self.project_name,
            "metadata_fingerprint": self.metadata_fingerprint,
            "timestamp": self.timestamp,
            "session_id": self.session_id,
            "scope": self.scope,
            "capabilities": list(self.capabilities),
            "policy_version": self.policy_version,
            "status": self.status,
            "score": self.score,
            "score_display": self.score_display,
            "coverage": self.coverage,
            "category_metrics": [c.to_dict() for c in self.category_metrics],
            "callouts": self.callouts.to_dict(),
            "rule_results": [r.to_dict() for r in self.rule_results],
            "findings": [f.to_dict() for f in self.findings],
            "recommendations": [r.to_dict() for r in self.recommendations],
            "unavailable_checks": list(self.unavailable_checks),
            "history": [h.to_dict() for h in self.history],
            "methodology": dict(self.methodology),
        }
