"""Model Health score/coverage helpers + Contoso fixture (spec §4 / §10)."""

from __future__ import annotations

import json

from companion.health import (
    DEFAULT_CATEGORY_WEIGHTS,
    FIXTURE_CATEGORY_SCORES,
    ModelHealthService,
    contoso_demo_snapshot,
    coverage_fraction,
    display_score,
    export_report,
    format_ratio_label,
    missing_data_examples,
    object_rule_score,
    overall_score,
    score_band,
    should_withhold_overall,
)


def test_fixture_weighted_score_displays_83():
    """Spec §4: category scores 70/80/90/95/85 → 82.5 → display 83.

    The written 82.75 in the spec is an arithmetic slip; half-up display still
    yields the intended 83.
    """
    raw = overall_score(FIXTURE_CATEGORY_SCORES)
    assert raw is not None
    assert abs(raw - 82.5) < 1e-9
    assert display_score(raw) == 83
    assert score_band(raw) == "Good"

    # Explicit weight expansion for the acceptance fixture.
    expected = (
        0.25 * 70
        + 0.25 * 80
        + 0.20 * 90
        + 0.15 * 95
        + 0.15 * 85
    )
    assert abs(expected - 82.5) < 1e-9
    assert DEFAULT_CATEGORY_WEIGHTS["bloat"] == 0.25


def test_contoso_snapshot_uses_scoring_helpers_not_hardcoded_83():
    snap = contoso_demo_snapshot()
    recomputed = overall_score({c.category: c.score for c in snap.category_metrics})
    assert snap.score == recomputed
    assert snap.score_display == display_score(recomputed) == 83
    assert snap.callouts.health_score_display == 83
    assert len(snap.recommendations) == 5
    assert snap.scope == "metadata-only"
    assert snap.coverage == 1.0


def test_missing_category_renormalizes_weights():
    measured = {
        "bloat": 70.0,
        "definitions": 80.0,
        "maintenance": 90.0,
        # naming + folders missing
    }
    raw = overall_score(measured)
    # Weights 0.25+0.25+0.20 = 0.70 → renormalize
    expected = (0.25 * 70 + 0.25 * 80 + 0.20 * 90) / 0.70
    assert raw is not None
    assert abs(raw - expected) < 1e-9


def test_object_rule_score_and_zero_denominator():
    assert object_rule_score(passed=8, evaluated=10) == 80.0
    assert object_rule_score(passed=0, evaluated=0) is None


def test_coverage_withholds_overall_below_threshold():
    assert coverage_fraction(measured_weight=0.5, applicable_weight=1.0) == 0.5
    assert should_withhold_overall(0.5) is True
    assert should_withhold_overall(0.70) is False
    assert should_withhold_overall(None) is True


def test_honest_missing_data_labels_never_fake_zero():
    assert format_ratio_label(None, None) == "Not available"
    assert format_ratio_label(0, 10, not_configured=True) == "Not configured"
    assert format_ratio_label(0, 0) == "Not applicable"
    assert format_ratio_label(3, 10, partial=True) == "Partial coverage · 3/10 (30%)"
    # Present zeros are allowed only when denominators are known.
    assert format_ratio_label(0, 10) == "0/10 (0%)"


def test_naming_not_configured_does_not_claim_full_compliance():
    examples = missing_data_examples()
    snap = examples["naming_not_configured"]
    naming = next(c for c in snap.category_metrics if c.category == "naming")
    assert naming.status == "not_configured"
    assert naming.score is None
    assert snap.callouts.naming_consistency_label == "Not configured"
    assert snap.coverage is not None and snap.coverage < 1.0
    assert "Partial coverage" in snap.callouts.coverage_label


def test_dashboard_payload_has_ask_rune_prompts_and_no_ai_side_effect():
    svc = ModelHealthService(session_id="test-session", demo_mode=True)
    dash = svc.dashboard()
    assert dash["empty"] is False
    assert dash["title"] == "Model Health"
    assert set(dash["ask_rune_prompts"]) >= {
        "bloat",
        "definitions",
        "maintenance",
        "naming",
        "folders",
        "dax_safety",
    }
    assert dash["audit"]["score_display"] == 83
    assert dash["freshness"]["scope"] == "metadata-only"
    assert dash["inventory"]["size_label"] == "Not available"
    assert dash["diagnostics"][0]["id"] == "dax_safety"
    assert dash["diagnostics"][0]["scored"] is False
    # DAX Safety must not alter the five-category weighted score.
    assert "dax_safety" not in {c["category"] for c in dash["audit"]["category_metrics"]}
    # Findings panel: exactly two actor buckets with Contoso fixture rows.
    assert set(dash["findings"]) >= {"rune_can_fix", "needs_review"}
    assert len(dash["findings"]["rune_can_fix"]) >= 1
    assert len(dash["findings"]["needs_review"]) >= 1
    assert dash["findings"]["rune_can_fix"][0]["rule_id"]
    assert dash["findings"]["rune_can_fix"][0].get("cta_label") == "Include in pass"
    assert dash["findings"]["needs_review"][0].get("cta_label")
    assert dash["findings"]["needs_review"][0].get("cta_prompt")
    # Report Center: category-scoped downloads, distinct from overview Export Report.
    assert dash["report_center"]["title"] == "Report Center"
    cats = {item["category"] for item in dash["report_center"]["items"]}
    assert {"bloat", "definitions", "maintenance", "naming", "folders", "dax_safety"} <= cats
    overview_ids = {r["id"] for r in dash["report_types"]}
    assert "executive" in overview_ids
    assert "bloat" not in overview_ids  # category reports live in Report Center
    # Export stays local.
    exported = svc.export("executive", "markdown")
    assert exported["ok"] is True
    assert "Health score" in exported["content"]
    assert "No AI request" in exported["content"]


def test_export_json_round_trips_audit_id():
    snap = contoso_demo_snapshot()
    payload = export_report(snap, "full", "json")
    data = json.loads(payload["content"])
    assert data["audit"]["audit_id"] == snap.audit_id
    assert data["report_type"] == "full"
