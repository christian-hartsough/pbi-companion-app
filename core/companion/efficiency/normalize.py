"""Map provider-specific usage into disjoint normalized billing buckets."""

from __future__ import annotations

from typing import Any

from .types import CompletenessFlags, NormalizedUsage


def _int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def normalize_anthropic_raw(usage: dict[str, Any] | None) -> tuple[NormalizedUsage, CompletenessFlags]:
    """Anthropic Messages API shape: `input_tokens` excludes cache read/write.

    Wire fields: input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens.
    Absent cache keys → None (not zero). Present keys may be zero.
    """
    flags = CompletenessFlags()
    if not usage:
        flags.missing_usage = True
        return NormalizedUsage(usage_source="unavailable"), flags

    has_any = any(
        key in usage
        for key in (
            "input_tokens",
            "output_tokens",
            "cache_read_input_tokens",
            "cache_creation_input_tokens",
        )
    )
    if not has_any:
        flags.missing_usage = True
        return NormalizedUsage(usage_source="unavailable"), flags

    uncached = _int_or_none(usage["input_tokens"]) if "input_tokens" in usage else None
    output_total = _int_or_none(usage["output_tokens"]) if "output_tokens" in usage else None
    cache_read = (
        _int_or_none(usage["cache_read_input_tokens"]) if "cache_read_input_tokens" in usage else None
    )
    cache_write = (
        _int_or_none(usage["cache_creation_input_tokens"]) if "cache_creation_input_tokens" in usage else None
    )
    cache_write_1h = None
    for key in ("cache_creation_1h_tokens", "cache_write_1h_tokens"):
        if key in usage:
            cache_write_1h = _int_or_none(usage[key])
            break

    if cache_read is None and cache_write is None:
        flags.unsupported_caching = True

    if uncached is not None and cache_read is not None and cache_write is not None:
        input_total = uncached + cache_read + cache_write
    elif uncached is not None and cache_read is None and cache_write is None:
        input_total = uncached
    else:
        input_total = None

    return NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=input_total,
        input_uncached_tokens=uncached,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        cache_write_1h_tokens=cache_write_1h,
        output_total_tokens=output_total,
        reasoning_tokens=_int_or_none(usage.get("reasoning_tokens")) if "reasoning_tokens" in usage else None,
    ), flags


def normalize_pydantic_usage(usage: Any | None) -> tuple[NormalizedUsage, CompletenessFlags]:
    """Pydantic AI RequestUsage/RunUsage: `input_tokens` is inclusive of cache read/write.

    Derives disjoint uncached = input_total - cache_read - cache_write.
    Attribute defaults of 0 mean reported zero, not missing.
    """
    flags = CompletenessFlags()
    if usage is None:
        flags.missing_usage = True
        return NormalizedUsage(usage_source="unavailable"), flags

    unmeasured = int(getattr(usage, "unmeasured_requests", 0) or 0)
    input_total = _int_or_none(getattr(usage, "input_tokens", None))
    output_total = _int_or_none(getattr(usage, "output_tokens", None))
    cache_read = int(getattr(usage, "cache_read_tokens", 0) or 0)
    cache_write = int(getattr(usage, "cache_write_tokens", 0) or 0)
    cache_write_1h = int(getattr(usage, "cache_write_1h_tokens", 0) or 0)
    reasoning = int(getattr(usage, "output_reasoning_tokens", 0) or 0)

    if unmeasured and not input_total and not output_total:
        flags.missing_usage = True
        return NormalizedUsage(usage_source="unavailable", unmeasured_requests=unmeasured), flags

    uncached = None if input_total is None else max(0, input_total - cache_read - cache_write)

    return NormalizedUsage(
        usage_source="provider_reported",
        input_total_tokens=input_total,
        input_uncached_tokens=uncached,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        cache_write_1h_tokens=cache_write_1h if cache_write_1h else None,
        output_total_tokens=output_total,
        reasoning_tokens=reasoning if reasoning else None,
        unmeasured_requests=unmeasured,
    ), flags
