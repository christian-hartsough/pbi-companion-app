"""Cost and savings formulas (Rune Efficiency spec §6).

Rates are per one million tokens. Categories must be mutually exclusive.
Unknown fields stay None — never silently priced as zero.
"""

from __future__ import annotations

from decimal import Decimal

from .pricing import PriceSnapshot
from .types import CompletenessFlags, CostBreakdown, NormalizedUsage

MTOK = Decimal("1000000")


def compute_costs(
    usage: NormalizedUsage,
    snapshot: PriceSnapshot | None,
    *,
    baseline_input_tokens: int | None = None,
) -> tuple[CostBreakdown, CompletenessFlags]:
    """Compute calculated / standard / baseline costs and savings attribution.

    Phase 1 often has no baseline → savings fields stay None while calculated cost still works
    when usage and rates are complete.
    """
    flags = CompletenessFlags()
    if snapshot is None:
        flags.missing_prices = True
        return CostBreakdown(currency="USD", price_snapshot_id=None), flags

    uncached = usage.input_uncached_tokens
    cache_read = usage.cache_read_tokens
    cache_write = usage.cache_write_tokens
    cache_write_1h = usage.cache_write_1h_tokens or 0
    output_tokens = usage.output_total_tokens
    submitted = usage.input_total_tokens

    calculated: Decimal | None = None
    if (
        uncached is not None
        and cache_read is not None
        and cache_write is not None
        and output_tokens is not None
        and snapshot.cache_read_per_mtok is not None
    ):
        write_1h = min(cache_write_1h, cache_write)
        write_default = cache_write - write_1h
        if write_1h and snapshot.cache_write_1h_per_mtok is None:
            flags.missing_prices = True
        elif write_default and snapshot.cache_write_per_mtok is None:
            flags.missing_prices = True
        else:
            write_default_rate = snapshot.cache_write_per_mtok or Decimal("0")
            write_1h_rate = snapshot.cache_write_1h_per_mtok or Decimal("0")
            calculated = (
                (
                    Decimal(uncached) * snapshot.standard_input_per_mtok
                    + Decimal(cache_read) * snapshot.cache_read_per_mtok
                    + Decimal(write_default) * write_default_rate
                    + Decimal(write_1h) * write_1h_rate
                    + Decimal(output_tokens) * snapshot.output_per_mtok
                )
                / MTOK
                + snapshot.other_fees
            )
    else:
        # Incomplete token or rate coverage — do not invent zeros.
        if uncached is None or output_tokens is None or cache_read is None or cache_write is None:
            pass
        else:
            flags.missing_prices = True

    standard: Decimal | None = None
    if submitted is not None and output_tokens is not None:
        standard = (
            (Decimal(submitted) * snapshot.standard_input_per_mtok + Decimal(output_tokens) * snapshot.output_per_mtok)
            / MTOK
            + snapshot.other_fees
        )

    baseline_cost: Decimal | None = None
    context_reduction_pct: Decimal | None = None
    if baseline_input_tokens is not None and baseline_input_tokens > 0 and output_tokens is not None:
        baseline_cost = (
            (
                Decimal(baseline_input_tokens) * snapshot.standard_input_per_mtok
                + Decimal(output_tokens) * snapshot.output_per_mtok
            )
            / MTOK
            + snapshot.other_fees
        )
        if submitted is not None:
            context_reduction_pct = Decimal(baseline_input_tokens - submitted) / Decimal(baseline_input_tokens)

    rune_savings = (baseline_cost - standard) if baseline_cost is not None and standard is not None else None
    provider_savings = (standard - calculated) if standard is not None and calculated is not None else None
    total_savings = (
        baseline_cost - calculated if baseline_cost is not None and calculated is not None else None
    )
    savings_pct = (
        total_savings / baseline_cost
        if total_savings is not None and baseline_cost is not None and baseline_cost != 0
        else None
    )
    cache_read_ratio = (
        Decimal(cache_read) / Decimal(submitted)
        if submitted and submitted > 0 and cache_read is not None
        else None
    )

    return CostBreakdown(
        currency=snapshot.currency,
        price_snapshot_id=snapshot.snapshot_id,
        calculated_cost=calculated,
        standard_rate_cost=standard,
        baseline_cost=baseline_cost,
        rune_savings=rune_savings,
        provider_savings=provider_savings,
        total_savings=total_savings,
        savings_pct=savings_pct,
        context_reduction_pct=context_reduction_pct,
        cache_read_ratio=cache_read_ratio,
    ), flags
