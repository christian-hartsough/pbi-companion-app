"""Contoso demo Model Health audit fixture (spec §4 test numbers).

Category scores 70 / 80 / 90 / 95 / 85 → weighted 82.75 → display 83.
Does not hardcode the overall display score — scoring helpers compute it.
"""

from __future__ import annotations

from .scoring import (
    display_score,
    format_ratio_label,
    overall_score,
    score_band,
)
from .types import (
    ASK_RUNE_PROMPTS,
    CATEGORY_LABELS,
    DEFAULT_CATEGORY_WEIGHTS,
    POLICY_VERSION,
    AuditSnapshot,
    CategoryId,
    CategoryMetrics,
    Finding,
    HealthCallouts,
    Recommendation,
    RuleResult,
    SessionHealthSummary,
)

CONTOSO_PROJECT_ID = "contoso-sales"
CONTOSO_PROJECT_NAME = "Contoso Sales"
CONTOSO_AUDIT_ID = "audit-contoso-demo-001"
CONTOSO_SESSION_ID = "session-contoso-demo"
CONTOSO_FINGERPRINT = "pbip-meta-contoso-v3"
CONTOSO_TIMESTAMP = "2026-12-02T14:12:00-05:00"
PREV_AUDIT_ID = "audit-contoso-demo-000"
PREV_TIMESTAMP = "2026-12-01T11:40:00-05:00"

# Spec fixture category scores (complete coverage).
FIXTURE_CATEGORY_SCORES: dict[CategoryId, float] = {
    "bloat": 70.0,
    "definitions": 80.0,
    "maintenance": 90.0,
    "naming": 95.0,
    "folders": 85.0,
}


def _rule(
    rule_id: str,
    category: CategoryId,
    *,
    evaluated: int,
    passed: int,
    score: float,
    exempt: int = 0,
) -> RuleResult:
    return RuleResult(
        rule_id=rule_id,
        category=category,
        criteria_version="v1",
        status="measured",
        applicable=evaluated + exempt,
        evaluated=evaluated,
        passed=passed,
        failed=evaluated - passed,
        exempt=exempt,
        unknown=0,
        score=score,
    )


def contoso_demo_snapshot(
    *,
    session_id: str | None = None,
    project_id: str = CONTOSO_PROJECT_ID,
) -> AuditSnapshot:
    """Build a complete Contoso metadata-only audit that exercises score math."""
    sid = session_id or CONTOSO_SESSION_ID
    scores = dict(FIXTURE_CATEGORY_SCORES)
    raw = overall_score(scores)
    shown = display_score(raw)
    band = score_band(raw)
    coverage = 1.0

    # Inventory / callout counts chosen to feel realistic for Contoso Sales.
    unused_measures = 4
    unused_columns = 3
    duplicate_groups = 2
    def_documented, def_eligible = 36, 45
    naming_passed, naming_eval = 57, 60
    folder_passed, folder_eval = 34, 40
    confirmed_issues = 3
    critical_issues = 1
    review_candidates = 5

    rules = [
        _rule("bloat.unused_measures", "bloat", evaluated=28, passed=24, score=70.0),
        _rule("bloat.unused_columns", "bloat", evaluated=40, passed=37, score=70.0, exempt=2),
        _rule("bloat.exact_duplicates", "bloat", evaluated=28, passed=26, score=70.0),
        _rule("def.measure_coverage", "definitions", evaluated=28, passed=22, score=80.0),
        _rule("def.table_coverage", "definitions", evaluated=6, passed=5, score=80.0),
        _rule("def.column_coverage", "definitions", evaluated=11, passed=9, score=80.0),
        _rule("maint.broken_refs", "maintenance", evaluated=68, passed=66, score=90.0),
        _rule("maint.format_strings", "maintenance", evaluated=28, passed=26, score=90.0),
        _rule("naming.standards", "naming", evaluated=naming_eval, passed=naming_passed, score=95.0),
        _rule("folders.placement", "folders", evaluated=folder_eval, passed=folder_passed, score=85.0),
    ]

    findings = [
        Finding(
            finding_id="f-broken-1",
            audit_id=CONTOSO_AUDIT_ID,
            rule_id="maint.broken_refs",
            object_id="Measure.Prior Year Margin",
            category="maintenance",
            severity="critical",
            confidence="confirmed",
            reason="Unresolved reference to [Margin % Legacy].",
            evidence="Expression references a measure that is not in the model.",
        ),
        Finding(
            finding_id="f-broken-2",
            audit_id=CONTOSO_AUDIT_ID,
            rule_id="maint.broken_refs",
            object_id="Measure.Forecast Bridge",
            category="maintenance",
            severity="high",
            confidence="confirmed",
            reason="Unresolved reference to 'Fact Budget'[Amount_old].",
        ),
        Finding(
            finding_id="f-undoc-1",
            audit_id=CONTOSO_AUDIT_ID,
            rule_id="def.measure_coverage",
            object_id="Measure.Sales Amount",
            category="definitions",
            severity="medium",
            confidence="confirmed",
            reason="Business-facing measure has an empty description.",
        ),
        Finding(
            finding_id="f-dup-1",
            audit_id=CONTOSO_AUDIT_ID,
            rule_id="bloat.exact_duplicates",
            object_id="Measure.Total Sales / Measure.Sales Total",
            category="bloat",
            severity="medium",
            confidence="candidate",
            reason="Exact duplicate expression after comment/whitespace normalization.",
            scope_limitations=["External report consumers were not inspected."],
        ),
        Finding(
            finding_id="f-folder-1",
            audit_id=CONTOSO_AUDIT_ID,
            rule_id="folders.placement",
            object_id="Measure.YoY Growth",
            category="folders",
            severity="low",
            confidence="confirmed",
            reason="Eligible measure has no display folder.",
        ),
        Finding(
            finding_id="f-naming-1",
            audit_id=CONTOSO_AUDIT_ID,
            rule_id="naming.standards",
            object_id="Measure.sales_amount_ly",
            category="naming",
            severity="low",
            confidence="confirmed",
            reason="Does not match PascalCase-with-spaces naming standard.",
        ),
    ]

    recommendations = [
        Recommendation(
            recommendation_id="rec-1",
            audit_id=CONTOSO_AUDIT_ID,
            category="maintenance",
            finding_ids=["f-broken-1", "f-broken-2"],
            title="Repair 2 broken references",
            reason="Confirmed integrity findings block trustworthy calculations.",
            affected_count=2,
            priority=1,
            severity="critical",
            confidence="confirmed",
            risk="Low — restore or rewrite references after preview.",
            suggested_next_action="Ask Rune to propose fixes for approval.",
            measurable_improvement="+~2 maintenance points if both resolve.",
        ),
        Recommendation(
            recommendation_id="rec-2",
            audit_id=CONTOSO_AUDIT_ID,
            category="definitions",
            finding_ids=["f-undoc-1"],
            title="Document 9 business-facing measures",
            reason="Missing or placeholder descriptions on high-visibility measures.",
            affected_count=9,
            priority=2,
            severity="medium",
            confidence="confirmed",
            risk="None — documentation only.",
            suggested_next_action="Ask Rune to draft descriptions for approval.",
            measurable_improvement="Raises definition coverage toward 100%.",
        ),
        Recommendation(
            recommendation_id="rec-3",
            audit_id=CONTOSO_AUDIT_ID,
            category="bloat",
            finding_ids=["f-dup-1"],
            title="Review 2 duplicate calculation groups",
            reason="Expression similarity evidence; consolidation is not automatic.",
            affected_count=4,
            priority=3,
            severity="medium",
            confidence="candidate",
            risk="Medium — external consumers may still reference aliases.",
            suggested_next_action="Ask Rune for a safe consolidation plan.",
        ),
        Recommendation(
            recommendation_id="rec-4",
            audit_id=CONTOSO_AUDIT_ID,
            category="folders",
            finding_ids=["f-folder-1"],
            title="Organize 6 measures into display folders",
            reason="Eligible measures sit at the root with no folder assignment.",
            affected_count=6,
            priority=4,
            severity="low",
            confidence="confirmed",
            risk="Low — display-folder changes only.",
            suggested_next_action="Ask Rune for a folder assignment plan.",
        ),
        Recommendation(
            recommendation_id="rec-5",
            audit_id=CONTOSO_AUDIT_ID,
            category="naming",
            finding_ids=["f-naming-1"],
            title="Resolve 3 naming inconsistencies",
            reason="Active Standards naming rules failed on three objects.",
            affected_count=3,
            priority=5,
            severity="low",
            confidence="confirmed",
            risk="Medium — renames need dependency and collision checks.",
            suggested_next_action="Ask Rune for a rename plan with previews.",
        ),
    ]

    categories: list[CategoryMetrics] = [
        CategoryMetrics(
            category="bloat",
            label=CATEGORY_LABELS["bloat"],
            weight=DEFAULT_CATEGORY_WEIGHTS["bloat"],
            status="measured",
            score=scores["bloat"],
            coverage=1.0,
            summary="Moderate bloat risk · 7 potential unused · 2 duplicate groups",
            progress_label="70 / 100",
            passed=24,
            evaluated=28,
            issue_count=unused_measures + unused_columns,
            ask_rune_prompt=ASK_RUNE_PROMPTS["bloat"],
            details={
                "finding": "Potential unused + duplicates",
                "risk": "moderate",
                "potential_unused_measures": unused_measures,
                "potential_unused_columns": unused_columns,
                "duplicate_groups": duplicate_groups,
                "inventory": {
                    "tables": 6,
                    "columns": 42,
                    "measures": 28,
                    "relationships": 8,
                },
            },
        ),
        CategoryMetrics(
            category="definitions",
            label=CATEGORY_LABELS["definitions"],
            weight=DEFAULT_CATEGORY_WEIGHTS["definitions"],
            status="measured",
            score=scores["definitions"],
            coverage=1.0,
            summary="36 of 45 eligible objects have meaningful descriptions",
            progress_label=f"{def_documented}/{def_eligible}",
            passed=def_documented,
            evaluated=def_eligible,
            issue_count=def_eligible - def_documented,
            ask_rune_prompt=ASK_RUNE_PROMPTS["definitions"],
            details={
                "finding": "9 missing descriptions",
                "measures": {"documented": 22, "eligible": 28},
                "tables": {"documented": 5, "eligible": 6},
                "columns": {"documented": 9, "eligible": 11},
            },
        ),
        CategoryMetrics(
            category="maintenance",
            label=CATEGORY_LABELS["maintenance"],
            weight=DEFAULT_CATEGORY_WEIGHTS["maintenance"],
            status="measured",
            score=scores["maintenance"],
            coverage=1.0,
            summary="3 confirmed issues · 1 critical · 5 review candidates",
            progress_label="90 / 100",
            passed=66,
            evaluated=68,
            issue_count=confirmed_issues,
            ask_rune_prompt=ASK_RUNE_PROMPTS["maintenance"],
            details={
                "finding": "2 broken references",
                "confirmed": confirmed_issues,
                "critical": critical_issues,
                "review_candidates": review_candidates,
                "by_type": {
                    "broken_references": 2,
                    "format_strings": 1,
                    "relationship_review": 3,
                    "dax_complexity": 2,
                },
            },
        ),
        CategoryMetrics(
            category="naming",
            label=CATEGORY_LABELS["naming"],
            weight=DEFAULT_CATEGORY_WEIGHTS["naming"],
            status="measured",
            score=scores["naming"],
            coverage=1.0,
            summary="57 of 60 objects pass active naming Standards",
            progress_label=f"{naming_passed}/{naming_eval}",
            passed=naming_passed,
            evaluated=naming_eval,
            issue_count=naming_eval - naming_passed,
            ask_rune_prompt=ASK_RUNE_PROMPTS["naming"],
            details={
                "finding": "3 Standards misses",
                "violations": naming_eval - naming_passed,
                "standards_configured": True,
            },
        ),
        CategoryMetrics(
            category="folders",
            label=CATEGORY_LABELS["folders"],
            weight=DEFAULT_CATEGORY_WEIGHTS["folders"],
            status="measured",
            score=scores["folders"],
            coverage=1.0,
            summary="34 of 40 eligible objects meet folder placement rules",
            progress_label=f"{folder_passed}/{folder_eval}",
            passed=folder_passed,
            evaluated=folder_eval,
            issue_count=folder_eval - folder_passed,
            ask_rune_prompt=ASK_RUNE_PROMPTS["folders"],
            details={
                "finding": "6 without folders",
                "unorganized": 6,
                "folder_count": 11,
                "standards_configured": True,
            },
        ),
    ]

    callouts = HealthCallouts(
        health_score=raw,
        health_score_display=shown,
        health_band=band,
        coverage=coverage,
        coverage_label="100% coverage · metadata-only",
        score_delta=3.0,
        score_delta_label="+3 vs previous session",
        bloat_risk="moderate",
        bloat_risk_label="Moderate · 7 potential unused · 2 duplicate groups",
        potential_unused=unused_measures + unused_columns,
        duplicate_groups=duplicate_groups,
        definition_coverage=def_documented / def_eligible,
        definition_coverage_label=format_ratio_label(def_documented, def_eligible),
        definition_documented=def_documented,
        definition_eligible=def_eligible,
        naming_consistency=naming_passed / naming_eval,
        naming_consistency_label=format_ratio_label(naming_passed, naming_eval),
        naming_passed=naming_passed,
        naming_evaluated=naming_eval,
        folder_organization=folder_passed / folder_eval,
        folder_organization_label=format_ratio_label(folder_passed, folder_eval),
        folder_passed=folder_passed,
        folder_evaluated=folder_eval,
        maintenance_confirmed=confirmed_issues,
        maintenance_critical=critical_issues,
        maintenance_candidates=review_candidates,
        maintenance_label=f"{confirmed_issues} confirmed · {critical_issues} critical · {review_candidates} to review",
    )

    history = [
        SessionHealthSummary(
            project_id=project_id,
            session_id="session-contoso-prev",
            first_audit_id=PREV_AUDIT_ID,
            latest_audit_id=PREV_AUDIT_ID,
            first_timestamp=PREV_TIMESTAMP,
            latest_timestamp=PREV_TIMESTAMP,
            policy_version=POLICY_VERSION,
            scope="metadata-only",
            coverage=1.0,
            overall_score=79.75,
            overall_score_display=80,
            category_scores={
                "bloat": 68.0,
                "definitions": 76.0,
                "maintenance": 88.0,
                "naming": 93.0,
                "folders": 82.0,
            },
            metrics={
                "potential_unused": 9,
                "duplicate_groups": 3,
                "definition_missing": 12,
                "confirmed_issues": 4,
                "naming_violations": 5,
                "unorganized": 8,
            },
            comparable=True,
        ),
        SessionHealthSummary(
            project_id=project_id,
            session_id=sid,
            first_audit_id=CONTOSO_AUDIT_ID,
            latest_audit_id=CONTOSO_AUDIT_ID,
            first_timestamp=CONTOSO_TIMESTAMP,
            latest_timestamp=CONTOSO_TIMESTAMP,
            policy_version=POLICY_VERSION,
            scope="metadata-only",
            coverage=coverage,
            overall_score=raw,
            overall_score_display=shown,
            category_scores=dict(scores),
            metrics={
                "potential_unused": unused_measures + unused_columns,
                "duplicate_groups": duplicate_groups,
                "definition_missing": def_eligible - def_documented,
                "confirmed_issues": confirmed_issues,
                "naming_violations": naming_eval - naming_passed,
                "unorganized": 6,
            },
            comparable=True,
            note="Current session baseline",
        ),
    ]

    return AuditSnapshot(
        audit_id=CONTOSO_AUDIT_ID,
        project_id=project_id,
        project_name=CONTOSO_PROJECT_NAME,
        metadata_fingerprint=CONTOSO_FINGERPRINT,
        timestamp=CONTOSO_TIMESTAMP,
        session_id=sid,
        scope="metadata-only",
        capabilities=["metadata_read", "standards_read", "expression_inspect"],
        policy_version=POLICY_VERSION,
        status="complete",
        score=raw,
        score_display=shown,
        coverage=coverage,
        category_metrics=categories,
        callouts=callouts,
        rule_results=rules,
        findings=findings,
        recommendations=recommendations,
        unavailable_checks=[
            "Measured storage footprint (not authorized in this session)",
            "Runtime refresh traces (not collected)",
        ],
        history=history,
        methodology={
            "title": "How the health score works",
            "summary": (
                "Weighted maintenance indicator from local metadata checks. "
                "Not a certification of correctness, performance, or security. "
                "Candidate findings stay diagnostic unless an explicit review policy scores them."
            ),
            "weights": dict(DEFAULT_CATEGORY_WEIGHTS),
            "coverage_threshold": 0.70,
            "scope": "metadata-only",
            "limitations": [
                "Missing inbound references do not prove global non-use.",
                "External reports, Excel, APIs, and security rules may be unobserved.",
                "AI Efficiency cost is tracked separately and never folded into this score.",
            ],
        },
    )


def missing_data_examples() -> dict[str, AuditSnapshot]:
    """Small snapshots that exercise honest unavailable / not-configured states."""
    base = contoso_demo_snapshot()

    # Naming rules absent → Not configured (do not claim 100%).
    naming_missing = contoso_demo_snapshot()
    naming_missing.audit_id = "audit-naming-unconfigured"
    for cat in naming_missing.category_metrics:
        if cat.category == "naming":
            cat.status = "not_configured"
            cat.score = None
            cat.coverage = None
            cat.summary = "No naming Standards configured"
            cat.progress_label = "Not configured"
            cat.passed = None
            cat.evaluated = None
            cat.details = {"standards_configured": False}
    naming_missing.callouts.naming_consistency = None
    naming_missing.callouts.naming_consistency_label = "Not configured"
    naming_missing.callouts.naming_passed = None
    naming_missing.callouts.naming_evaluated = None
    measured = {
        c.category: c.score
        for c in naming_missing.category_metrics
        if c.score is not None
    }
    naming_missing.score = overall_score(measured)
    naming_missing.score_display = display_score(naming_missing.score)
    # Coverage drops: naming weight still applicable but unevaluated.
    naming_weight = DEFAULT_CATEGORY_WEIGHTS["naming"]
    naming_missing.coverage = 1.0 - naming_weight
    naming_missing.callouts.coverage = naming_missing.coverage
    naming_missing.callouts.coverage_label = (
        f"Partial coverage · {naming_missing.coverage * 100:.0f}%"
    )
    naming_missing.callouts.health_score = naming_missing.score
    naming_missing.callouts.health_score_display = naming_missing.score_display
    naming_missing.callouts.health_band = score_band(naming_missing.score)
    naming_missing.status = "partial"

    # Storage footprint unavailable — keep other bloat metrics.
    storage_missing = contoso_demo_snapshot()
    storage_missing.audit_id = "audit-storage-unavailable"
    storage_missing.unavailable_checks = list(base.unavailable_checks) + [
        "Cardinality / storage metrics unavailable"
    ]
    for cat in storage_missing.category_metrics:
        if cat.category == "bloat":
            cat.details = {
                **cat.details,
                "storage_footprint": "Not available",
            }

    return {
        "naming_not_configured": naming_missing,
        "storage_not_available": storage_missing,
    }
