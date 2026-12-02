"""Normalized usage and efficiency event types (Rune Efficiency Phase 1).

Monetary amounts use Decimal. Token fields that the provider did not report stay None —
missing is never treated as zero for pricing decisions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any, Literal

EventKind = Literal["api_attempt", "local_operation"]
UsageSource = Literal["provider_reported", "estimated", "unavailable"]
AttemptStatus = Literal["pending", "succeeded", "failed", "cancelled"]
ExecutionTag = Literal["local", "hybrid", "ai"]


@dataclass
class CompletenessFlags:
    missing_usage: bool = False
    missing_prices: bool = False
    estimated_baseline: bool = False
    unsupported_caching: bool = False
    partial_failure: bool = False

    def to_dict(self) -> dict[str, bool]:
        return asdict(self)


@dataclass
class NormalizedUsage:
    """Disjoint billing buckets after provider-specific mapping.

    `input_total_tokens` is the sum of uncached + cache_read + cache_write when all known.
    """

    usage_source: UsageSource
    input_total_tokens: int | None = None
    input_uncached_tokens: int | None = None
    cache_read_tokens: int | None = None
    cache_write_tokens: int | None = None
    cache_write_1h_tokens: int | None = None
    output_total_tokens: int | None = None
    reasoning_tokens: int | None = None
    unmeasured_requests: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CostBreakdown:
    """Nullable monetary amounts in the catalog currency. None means unavailable, not $0."""

    currency: str
    price_snapshot_id: str | None
    calculated_cost: Decimal | None = None
    standard_rate_cost: Decimal | None = None
    baseline_cost: Decimal | None = None
    rune_savings: Decimal | None = None
    provider_savings: Decimal | None = None
    total_savings: Decimal | None = None
    savings_pct: Decimal | None = None
    context_reduction_pct: Decimal | None = None
    cache_read_ratio: Decimal | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"currency": self.currency, "price_snapshot_id": self.price_snapshot_id}
        for key, value in asdict(self).items():
            if key in out:
                continue
            out[key] = None if value is None else str(value)
        return out


@dataclass
class OptimizationEvent:
    """Ordered instrumentation for a context transform. Phase 1 may leave this empty."""

    technique_id: str
    tokens_removed: int = 0
    tokens_inserted: int = 0
    net_tokens: int = 0
    notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class UsageEvent:
    """One append-only ledger record: an API attempt or a verified local operation."""

    event_id: str
    event_kind: EventKind
    operation_id: str
    attempt_id: str
    session_id: str
    timestamp_utc: str
    status: AttemptStatus
    provider: str | None = None
    model: str | None = None
    endpoint_type: str | None = None
    stage: str | None = None
    action: str | None = None
    execution_tag: ExecutionTag | None = None
    message_id: str | None = None
    workspace_id: str | None = None
    provider_request_id: str | None = None
    idempotency_key: str | None = None
    usage: NormalizedUsage | None = None
    baseline_input_tokens: int | None = None
    baseline_method_id: str | None = None
    baseline_version: str | None = None
    optimization_events: list[OptimizationEvent] = field(default_factory=list)
    costs: CostBreakdown | None = None
    completeness: CompletenessFlags = field(default_factory=CompletenessFlags)
    latency_ms: float | None = None
    # Local operations only: whether an API call was avoided under a defined baseline.
    api_call_avoided: bool | None = None
    local_cache_hit: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.usage is not None:
            data["usage"] = self.usage.to_dict()
        if self.costs is not None:
            data["costs"] = self.costs.to_dict()
        data["completeness"] = self.completeness.to_dict()
        data["optimization_events"] = [e.to_dict() for e in self.optimization_events]
        return data


def money(value: str | int | float | Decimal) -> Decimal:
    """Parse a monetary or rate value as Decimal (never float arithmetic)."""
    return Decimal(str(value))
