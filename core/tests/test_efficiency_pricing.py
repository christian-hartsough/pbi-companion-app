"""Normalized usage, pricing, and §6.2 acceptance fixture (Rune Efficiency Phase 1)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic_ai.usage import RequestUsage

from companion.efficiency import (
    EfficiencyService,
    PriceCatalog,
    compute_costs,
    money,
    normalize_anthropic_raw,
    normalize_pydantic_usage,
    sanitize_record,
)
from companion.efficiency.types import NormalizedUsage


def test_acceptance_fixture_one_request_exact_amounts():
    """Spec §6.2 — exact dollar amounts before display rounding."""
    catalog = PriceCatalog.example_fixture()
    snapshot = catalog.snapshot_for("anthropic", "fixture-model")
    assert snapshot is not None
    usage = NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=6000,
        input_uncached_tokens=2000,
        cache_read_tokens=4000,
        cache_write_tokens=0,
        output_total_tokens=1000,
    )
    costs, flags = compute_costs(usage, snapshot, baseline_input_tokens=10_000)
    assert not flags.missing_prices
    assert costs.baseline_cost == money("0.0450")
    assert costs.standard_rate_cost == money("0.0330")
    assert costs.calculated_cost == money("0.0222")
    assert costs.rune_savings == money("0.0120")
    assert costs.provider_savings == money("0.0108")
    assert costs.total_savings == money("0.0228")
    assert costs.savings_pct == money("0.0228") / money("0.0450")
    assert abs(float(costs.savings_pct) - 0.5066667) < 1e-6
    assert costs.context_reduction_pct == money("0.4")
    assert costs.cache_read_ratio == money("4000") / money("6000")
    # Accounting identities
    assert costs.rune_savings + costs.provider_savings == costs.total_savings
    assert costs.baseline_cost - costs.total_savings == costs.calculated_cost


def test_acceptance_fixture_thousand_requests_scales():
    catalog = PriceCatalog.example_fixture()
    snapshot = catalog.snapshot_for("anthropic", "fixture-model")
    usage = NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=6000,
        input_uncached_tokens=2000,
        cache_read_tokens=4000,
        cache_write_tokens=0,
        output_total_tokens=1000,
    )
    costs, _ = compute_costs(usage, snapshot, baseline_input_tokens=10_000)
    n = 1000
    assert costs.baseline_cost * n == money("45.00")
    assert costs.standard_rate_cost * n == money("33.00")
    assert costs.calculated_cost * n == money("22.20")
    assert costs.rune_savings * n == money("12.00")
    assert costs.provider_savings * n == money("10.80")
    assert costs.total_savings * n == money("22.80")


def test_cache_write_premium_can_produce_negative_provider_savings():
    catalog = PriceCatalog({
        "catalog_id": "write-premium",
        "currency": "USD",
        "models": [{
            "provider": "anthropic",
            "model": "m",
            "effective_from": "2020-01-01",
            "standard_input_per_mtok": "3.00",
            "cache_read_per_mtok": "0.30",
            "cache_write_per_mtok": "30.00",
            "output_per_mtok": "15.00",
            "other_fees": "0",
        }],
    })
    snap = catalog.snapshot_for("anthropic", "m")
    usage = NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=3000,
        input_uncached_tokens=1000,
        cache_read_tokens=0,
        cache_write_tokens=2000,
        output_total_tokens=0,
    )
    costs, _ = compute_costs(usage, snap, baseline_input_tokens=3000)
    assert costs.provider_savings is not None
    assert costs.provider_savings < 0


def test_missing_baseline_suppresses_savings_not_cost():
    catalog = PriceCatalog.example_fixture()
    snap = catalog.snapshot_for("anthropic", "fixture-model")
    usage = NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=6000,
        input_uncached_tokens=2000,
        cache_read_tokens=4000,
        cache_write_tokens=0,
        output_total_tokens=1000,
    )
    costs, _ = compute_costs(usage, snap, baseline_input_tokens=None)
    assert costs.calculated_cost == money("0.0222")
    assert costs.baseline_cost is None
    assert costs.rune_savings is None
    assert costs.total_savings is None
    assert costs.savings_pct is None


def test_unknown_model_rate_leaves_cost_none():
    catalog = PriceCatalog.example_fixture()
    assert catalog.snapshot_for("anthropic", "unknown-model-xyz") is None
    usage = NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=100,
        input_uncached_tokens=100,
        cache_read_tokens=0,
        cache_write_tokens=0,
        output_total_tokens=10,
    )
    costs, flags = compute_costs(usage, None)
    assert flags.missing_prices
    assert costs.calculated_cost is None


def test_anthropic_raw_disjoint_buckets():
    usage, flags = normalize_anthropic_raw({
        "input_tokens": 2000,
        "output_tokens": 1000,
        "cache_read_input_tokens": 4000,
        "cache_creation_input_tokens": 0,
    })
    assert usage.input_uncached_tokens == 2000
    assert usage.cache_read_tokens == 4000
    assert usage.cache_write_tokens == 0
    assert usage.input_total_tokens == 6000
    assert not flags.missing_usage


def test_anthropic_raw_absent_cache_keys_are_none_not_zero():
    usage, flags = normalize_anthropic_raw({"input_tokens": 50, "output_tokens": 9})
    assert usage.cache_read_tokens is None
    assert usage.cache_write_tokens is None
    assert flags.unsupported_caching


def test_pydantic_inclusive_input_derives_uncached():
    reported = RequestUsage(input_tokens=6000, output_tokens=1000, cache_read_tokens=4000, cache_write_tokens=0)
    usage, _ = normalize_pydantic_usage(reported)
    assert usage.input_total_tokens == 6000
    assert usage.input_uncached_tokens == 2000
    assert usage.cache_read_tokens == 4000


def test_sanitize_strips_prompts_and_keys():
    clean = sanitize_record({
        "event_kind": "api_attempt",
        "prompt": "secret user text",
        "api_key": "sk-test",
        "usage": {"input_total_tokens": 3, "content": "nope"},
    })
    assert "prompt" not in clean
    assert "api_key" not in clean
    assert clean["usage"]["input_total_tokens"] == 3
    assert "content" not in clean["usage"]


def test_ledger_idempotent_and_survives_restart(tmp_path):
    svc = EfficiencyService(session_id="s1", data_root=tmp_path, catalog=PriceCatalog.example_fixture(),
                            provider="anthropic", model="fixture-model")
    first = svc.record_api_attempt(
        operation_id="op1",
        attempt_id="a1",
        provider_request_id="req-1",
        anthropic_raw={
            "input_tokens": 2000,
            "output_tokens": 1000,
            "cache_read_input_tokens": 4000,
            "cache_creation_input_tokens": 0,
        },
        baseline_input_tokens=10_000,
    )
    assert first is not None
    assert first["costs"]["calculated_cost"] == "0.0222"
    dup = svc.record_api_attempt(
        operation_id="op1",
        attempt_id="a1",
        provider_request_id="req-1",
        anthropic_raw={
            "input_tokens": 2000,
            "output_tokens": 1000,
            "cache_read_input_tokens": 4000,
            "cache_creation_input_tokens": 0,
        },
        baseline_input_tokens=10_000,
    )
    assert dup is None
    assert len(svc.ledger.for_session()) == 1

    reloaded = EfficiencyService(session_id="s1", data_root=tmp_path, catalog=PriceCatalog.example_fixture())
    assert len(reloaded.ledger.for_session()) == 1
    assert reloaded.aggregate_session()["calculated_cost"] == "0.0222"


def test_toolbelt_local_invocation_is_zero_ai_cost(tmp_path):
    """PR #20 hook shape: local Remove Comments / Compare / Save Snippet."""
    svc = EfficiencyService(session_id="s2", data_root=tmp_path)
    row = svc.ingest_tool_invocation({
        "tool": "remove-comments",
        "mode": "local",
        "billed": False,
        "path": "deterministic",
        "at": 1_700_000_000_000,
    })
    assert row is not None
    assert row["event_kind"] == "local_operation"
    assert row["costs"]["calculated_cost"] == "0"
    dash = svc.dashboard()
    assert dash["summary"]["local_operations"] == 1
    assert dash["summary"]["api_attempts"] == 0


def test_hybrid_unbilled_deterministic_path_is_local_cost(tmp_path):
    svc = EfficiencyService(session_id="s3", data_root=tmp_path)
    row = svc.ingest_tool_invocation({
        "tool": "optimize",
        "mode": "hybrid",
        "billed": False,
        "path": "deterministic",
        "at": 42,
        "detail": "CALCULATE nesting",
    })
    assert row["event_kind"] == "local_operation"
    assert row["execution_tag"] == "hybrid"
    assert row["api_call_avoided"] is True
    assert row["costs"]["calculated_cost"] == "0"


def test_local_only_session_cost_is_zero_not_unavailable(tmp_path):
    """Verified local toolbelt rows alone → Session: $0 · No AI (not Pricing unavailable)."""
    svc = EfficiencyService(session_id="local-only", data_root=tmp_path)
    assert svc.ingest_tool_invocation({
        "tool": "remove-comments",
        "mode": "local",
        "billed": False,
        "path": "deterministic",
        "at": 11,
    }) is not None
    assert svc.ingest_tool_invocation({
        "tool": "save-snippet",
        "mode": "local",
        "billed": False,
        "path": "deterministic",
        "at": 12,
    }) is not None
    agg = svc.aggregate_session()
    assert agg["api_attempts"] == 0
    assert agg["local_operations"] == 2
    assert Decimal(str(agg["calculated_cost"])) == 0
    assert agg["coverage"] == "local_only"
    label = svc.session_cost_label()
    assert label["empty"] is False
    assert label["local_only"] is True
    assert label["label"] == "Session: $0 · No AI"
    assert "Pricing unavailable" not in label["label"]


def test_billed_hybrid_and_ai_toolbelt_leave_cost_none(tmp_path):
    """Billed hybrid/AI shells must not look like $0 AI — cost stays None until the API row lands."""
    svc = EfficiencyService(session_id="s3b", data_root=tmp_path)
    hybrid = svc.ingest_tool_invocation({
        "tool": "optimize",
        "mode": "hybrid",
        "billed": True,
        "path": "ai",
        "at": 100,
    })
    ai = svc.ingest_tool_invocation({
        "tool": "explain",
        "mode": "ai",
        "billed": True,
        "path": "ai",
        "at": 101,
    })
    assert hybrid is not None and ai is not None
    assert hybrid["event_kind"] == "local_operation"
    assert hybrid["execution_tag"] == "hybrid"
    assert hybrid["api_call_avoided"] is False
    assert hybrid["costs"]["calculated_cost"] is None
    assert ai["execution_tag"] == "ai"
    assert ai["api_call_avoided"] is False
    assert ai["costs"]["calculated_cost"] is None
    dash = svc.dashboard()
    assert all(ev["costs"]["calculated_cost"] is None for ev in dash["events"])


def test_mixed_local_and_billed_shells_are_not_no_ai(tmp_path):
    """Verified $0 locals + billed shells (cost None) must not claim Session: $0 · No AI."""
    svc = EfficiencyService(session_id="mixed", data_root=tmp_path)
    assert svc.ingest_tool_invocation({
        "tool": "remove-comments",
        "mode": "local",
        "billed": False,
        "at": 1,
    }) is not None
    assert svc.ingest_tool_invocation({
        "tool": "optimize",
        "mode": "hybrid",
        "billed": True,
        "path": "ai",
        "at": 2,
    }) is not None
    agg = svc.aggregate_session()
    assert agg["coverage"] == "partial"
    assert agg["calculated_cost"] is None
    label = svc.session_cost_label()
    assert label["local_only"] is False
    assert "No AI" not in label["label"]
    assert label["label"] == "Session: Pricing unavailable"


def test_telemetry_failure_does_not_raise(tmp_path):
    svc = EfficiencyService(session_id="s4", data_root=tmp_path)
    # Force a bad ledger root by replacing append.
    svc.ledger.append = lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("disk"))  # type: ignore[method-assign]
    assert svc.record_api_attempt(operation_id="x", anthropic_raw={"input_tokens": 1, "output_tokens": 1}) is None


def test_dashboard_empty_state(tmp_path):
    svc = EfficiencyService(session_id="empty", data_root=tmp_path)
    dash = svc.dashboard()
    assert dash["empty"] is True
    assert "No usage recorded yet" in dash["empty_message"]
