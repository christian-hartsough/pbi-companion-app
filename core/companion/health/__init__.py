"""Rune Model Health: local audit contracts, scoring, Contoso fixture, exports."""

from .fixture import FIXTURE_CATEGORY_SCORES, contoso_demo_snapshot, missing_data_examples
from .reports import REPORT_LABELS, export_report, render_json, render_markdown
from .scoring import (
    category_score,
    coverage_fraction,
    display_score,
    format_percent_label,
    format_ratio_label,
    object_rule_score,
    overall_score,
    score_band,
    should_withhold_overall,
    weighted_mean,
)
from .service import ModelHealthService
from .types import (
    ASK_RUNE_PROMPTS,
    CATEGORY_LABELS,
    COVERAGE_SCORE_THRESHOLD,
    DEFAULT_CATEGORY_WEIGHTS,
    POLICY_VERSION,
    AuditSnapshot,
    CategoryMetrics,
    Finding,
    HealthCallouts,
    Recommendation,
    RuleResult,
    SessionHealthSummary,
)

__all__ = [
    "ASK_RUNE_PROMPTS",
    "AuditSnapshot",
    "CATEGORY_LABELS",
    "COVERAGE_SCORE_THRESHOLD",
    "DEFAULT_CATEGORY_WEIGHTS",
    "FIXTURE_CATEGORY_SCORES",
    "Finding",
    "HealthCallouts",
    "ModelHealthService",
    "POLICY_VERSION",
    "REPORT_LABELS",
    "Recommendation",
    "RuleResult",
    "SessionHealthSummary",
    "CategoryMetrics",
    "category_score",
    "contoso_demo_snapshot",
    "coverage_fraction",
    "display_score",
    "export_report",
    "format_percent_label",
    "format_ratio_label",
    "missing_data_examples",
    "object_rule_score",
    "overall_score",
    "render_json",
    "render_markdown",
    "score_band",
    "should_withhold_overall",
    "weighted_mean",
]
