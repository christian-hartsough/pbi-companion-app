"""Deterministic Model Health score and coverage helpers (spec §4).

Round only for display. Missing checks do not count as passed.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from .types import (
    COVERAGE_SCORE_THRESHOLD,
    DEFAULT_CATEGORY_WEIGHTS,
    CategoryId,
)


def object_rule_score(*, passed: int, evaluated: int) -> float | None:
    """Object-based rule score = 100 × passed / evaluated. None when unevaluable."""
    if evaluated <= 0:
        return None
    if passed < 0 or passed > evaluated:
        raise ValueError("passed must be between 0 and evaluated")
    return 100.0 * (passed / evaluated)


def weighted_mean(pairs: Iterable[tuple[float, float]]) -> float | None:
    """Weight × value pairs. Returns None when no positive weight remains."""
    total_w = 0.0
    total = 0.0
    for weight, value in pairs:
        if weight <= 0:
            continue
        total_w += weight
        total += weight * value
    if total_w <= 0:
        return None
    return total / total_w


def category_score(rule_scores: Iterable[tuple[float, float]]) -> float | None:
    """Category score = weighted mean of measured rule scores within the category."""
    return weighted_mean(rule_scores)


def overall_score(
    category_scores: dict[CategoryId, float | None],
    weights: dict[CategoryId, float] | None = None,
) -> float | None:
    """Overall = weighted mean of measured categories only (renormalized)."""
    w = weights or DEFAULT_CATEGORY_WEIGHTS
    pairs: list[tuple[float, float]] = []
    for cat, score in category_scores.items():
        if score is None:
            continue
        weight = w.get(cat)
        if weight is None or weight <= 0:
            continue
        pairs.append((weight, score))
    return weighted_mean(pairs)


def display_score(score: float | None) -> int | None:
    """Round only for display (half-up).

    Spec §4 fixture category scores 70/80/90/95/85 weight to 82.5 (the text's
    82.75 is an arithmetic slip). Half-up makes 82.5 display as 83.
    """
    if score is None:
        return None
    return int(Decimal(str(score)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def score_band(score: float | None) -> str | None:
    if score is None:
        return None
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Needs attention"
    return "Poor"


def coverage_fraction(
    *,
    measured_weight: float,
    applicable_weight: float,
) -> float | None:
    """Coverage = measured applicable weight / applicable configured weight."""
    if applicable_weight <= 0:
        return None
    if measured_weight < 0 or measured_weight > applicable_weight:
        raise ValueError("measured_weight must be between 0 and applicable_weight")
    return measured_weight / applicable_weight


def should_withhold_overall(
    coverage: float | None,
    *,
    threshold: float = COVERAGE_SCORE_THRESHOLD,
) -> bool:
    """Withhold overall score below coverage threshold or when coverage unknown."""
    if coverage is None:
        return True
    return coverage < threshold


def format_ratio_label(
    numerator: int | None,
    denominator: int | None,
    *,
    not_configured: bool = False,
    not_available: bool = False,
    not_applicable: bool = False,
    partial: bool = False,
) -> str:
    """Honest availability labels — never fake a zero when evidence is missing."""
    if not_available:
        return "Not available"
    if not_configured:
        return "Not configured"
    if not_applicable:
        return "Not applicable"
    if numerator is None or denominator is None:
        return "Not available"
    if denominator <= 0:
        return "Not applicable"
    pct = 100.0 * numerator / denominator
    label = f"{numerator}/{denominator} ({pct:.0f}%)"
    if partial:
        return f"Partial coverage · {label}"
    return label


def format_percent_label(
    fraction: float | None,
    *,
    not_configured: bool = False,
    not_available: bool = False,
    not_applicable: bool = False,
    partial: bool = False,
) -> str:
    if not_available:
        return "Not available"
    if not_configured:
        return "Not configured"
    if not_applicable:
        return "Not applicable"
    if fraction is None:
        return "Not available"
    label = f"{fraction * 100:.0f}%"
    if partial:
        return f"Partial coverage · {label}"
    return label
