"""Efficiency telemetry service: normalize → price → ledger, never break the AI path."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from .calculate import compute_costs
from .ledger import UsageLedger
from .normalize import normalize_anthropic_raw, normalize_pydantic_usage
from .pricing import PriceCatalog, PriceSnapshot
from .types import (
    AttemptStatus,
    CompletenessFlags,
    CostBreakdown,
    ExecutionTag,
    NormalizedUsage,
    UsageEvent,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _merge_flags(*flag_sets: CompletenessFlags) -> CompletenessFlags:
    out = CompletenessFlags()
    for flags in flag_sets:
        out.missing_usage = out.missing_usage or flags.missing_usage
        out.missing_prices = out.missing_prices or flags.missing_prices
        out.estimated_baseline = out.estimated_baseline or flags.estimated_baseline
        out.unsupported_caching = out.unsupported_caching or flags.unsupported_caching
        out.partial_failure = out.partial_failure or flags.partial_failure
    return out


def _money_str(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return f"{value:.4f}"


class EfficiencyService:
    """Session-scoped telemetry. All public methods swallow unexpected errors."""

    def __init__(
        self,
        *,
        session_id: str,
        data_root: Path | str | None = None,
        catalog: PriceCatalog | None = None,
        provider: str | None = None,
        model: str | None = None,
        demo_mode: bool = False,
    ) -> None:
        self.session_id = session_id
        self.demo_mode = demo_mode
        self.provider = provider
        self.model = model
        root = Path(data_root) if data_root is not None else None
        self.catalog = catalog or PriceCatalog.load_default(data_root=root)
        self.ledger = UsageLedger(session_id=session_id, root=root)
        # UI preferences (defaults on per spec).
        self.show_usage_details = True
        self.show_session_cost = True

    def record_api_attempt(
        self,
        *,
        operation_id: str,
        attempt_id: str | None = None,
        message_id: str | None = None,
        status: AttemptStatus = "succeeded",
        provider: str | None = None,
        model: str | None = None,
        pydantic_usage: Any | None = None,
        anthropic_raw: dict[str, Any] | None = None,
        baseline_input_tokens: int | None = None,
        stage: str | None = None,
        action: str | None = None,
        execution_tag: ExecutionTag | None = "ai",
        provider_request_id: str | None = None,
        latency_ms: float | None = None,
        endpoint_type: str | None = None,
    ) -> dict[str, Any] | None:
        try:
            provider = provider or self.provider
            model = model or self.model
            attempt = attempt_id or str(uuid.uuid4())
            idem = f"api:{provider or 'unknown'}:{provider_request_id or attempt}:{operation_id}"

            usage: NormalizedUsage
            flags: CompletenessFlags
            if pydantic_usage is not None:
                usage, flags = normalize_pydantic_usage(pydantic_usage)
            elif anthropic_raw is not None:
                usage, flags = normalize_anthropic_raw(anthropic_raw)
            else:
                usage, flags = NormalizedUsage(usage_source="unavailable"), CompletenessFlags(missing_usage=True)

            snapshot: PriceSnapshot | None = None
            if provider and model:
                snapshot = self.catalog.snapshot_for(provider, model)
            costs, price_flags = compute_costs(usage, snapshot, baseline_input_tokens=baseline_input_tokens)
            flags = _merge_flags(flags, price_flags)
            if status in ("failed", "cancelled") and usage.usage_source == "unavailable":
                flags.partial_failure = True

            event = UsageEvent(
                event_id=str(uuid.uuid4()),
                event_kind="api_attempt",
                operation_id=operation_id,
                attempt_id=attempt,
                session_id=self.session_id,
                timestamp_utc=_utc_now(),
                status=status,
                provider=provider,
                model=model,
                endpoint_type=endpoint_type,
                stage=stage,
                action=action,
                execution_tag=execution_tag,
                message_id=message_id,
                provider_request_id=provider_request_id,
                idempotency_key=idem,
                usage=usage,
                baseline_input_tokens=baseline_input_tokens,
                costs=costs,
                completeness=flags,
                latency_ms=latency_ms,
            )
            return self.ledger.append(event)
        except Exception:
            return None

    def record_local_operation(
        self,
        *,
        operation_id: str,
        action: str,
        execution_tag: ExecutionTag = "local",
        stage: str | None = "code",
        message_id: str | None = None,
        api_call_avoided: bool | None = None,
        local_cache_hit: bool | None = None,
        latency_ms: float | None = None,
        status: AttemptStatus = "succeeded",
        attempt_id: str | None = None,
        source_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Record a verified local/hybrid toolbelt action. No invented savings or AI cost."""
        try:
            attempt = attempt_id or str(uuid.uuid4())
            idem = f"local:{source_id or attempt}:{action}:{operation_id}"
            # Verified no-API paths (local tools or hybrid deterministic) are $0 AI cost — not "unknown".
            no_api = api_call_avoided is True or execution_tag == "local"
            costs = CostBreakdown(
                currency=self.catalog.currency,
                price_snapshot_id=None,
                calculated_cost=Decimal("0") if no_api else None,
            )
            event = UsageEvent(
                event_id=str(uuid.uuid4()),
                event_kind="local_operation",
                operation_id=operation_id,
                attempt_id=attempt,
                session_id=self.session_id,
                timestamp_utc=_utc_now(),
                status=status,
                stage=stage,
                action=action,
                execution_tag=execution_tag,
                message_id=message_id,
                idempotency_key=idem,
                usage=NormalizedUsage(usage_source="unavailable"),
                costs=costs,
                completeness=CompletenessFlags(),
                latency_ms=latency_ms,
                api_call_avoided=True if no_api else api_call_avoided,
                local_cache_hit=local_cache_hit,
            )
            return self.ledger.append(event)
        except Exception:
            return None

    def ingest_tool_invocation(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        """Consume workbench `rune:tool-invocation` / recordToolInvocation payloads (PR #20).

        Expected detail shape (from formula toolbelt):
        `{ tool, mode: local|hybrid|ai, billed, path?, at, detail? }`.
        Local/unbilled hybrid paths → local_operation ($0 AI). Billed AI paths without
        provider usage are noted as incomplete api shells; chat Session still owns token rows.
        """
        try:
            mode = str(payload.get("mode") or payload.get("execution") or payload.get("execution_tag") or "").lower()
            action = str(payload.get("tool") or payload.get("action") or "unknown")
            billed = bool(payload.get("billed")) if "billed" in payload else mode == "ai"
            path = payload.get("path")
            at = payload.get("at")
            source_id = f"{action}:{at or uuid.uuid4()}:{path or mode}"
            op_id = str(payload.get("operation_id") or f"toolbelt-{action}-{at or uuid.uuid4()}")

            # Verified local, or hybrid that stayed on the deterministic path (not billed).
            if mode == "local" or (mode == "hybrid" and not billed):
                return self.record_local_operation(
                    operation_id=op_id,
                    action=action,
                    execution_tag="local" if mode == "local" else "hybrid",
                    stage=str(payload.get("stage") or "code"),
                    source_id=source_id,
                    api_call_avoided=True,
                )
            if mode in ("hybrid", "ai") and billed:
                # Token/cost rows come from the subsequent chat API attempt; this marks the
                # trigger only. Leave calculated_cost None (api_call_avoided=False) so the UI
                # shows Unavailable — never paint billed shells as $0 AI.
                return self.record_local_operation(
                    operation_id=op_id,
                    action=action,
                    execution_tag=mode,  # type: ignore[arg-type]
                    stage=str(payload.get("stage") or "code"),
                    source_id=source_id,
                    api_call_avoided=False,
                )
            return None
        except Exception:
            return None

    def record_from_run_result(
        self,
        result: Any,
        *,
        operation_id: str,
        message_id: str | None = None,
        status: AttemptStatus = "succeeded",
        stage: str | None = None,
        started_s: float | None = None,
    ) -> list[dict[str, Any]]:
        """Extract per-response usage from a Pydantic AI run result; one ledger row per ModelResponse."""
        recorded: list[dict[str, Any]] = []
        try:
            latency_ms = None if started_s is None else round((time.perf_counter() - started_s) * 1000, 1)
            messages = []
            if hasattr(result, "new_messages"):
                try:
                    messages = list(result.new_messages())
                except Exception:
                    messages = []
            attempt_index = 0
            for msg in messages:
                usage = getattr(msg, "usage", None)
                kind = getattr(msg, "kind", None) or type(msg).__name__
                if usage is None and "ModelResponse" not in str(kind) and "ModelResponse" not in type(msg).__name__:
                    continue
                if usage is None:
                    continue
                attempt_index += 1
                provider = getattr(msg, "provider_name", None) or self.provider
                model = getattr(msg, "model_name", None) or self.model
                row = self.record_api_attempt(
                    operation_id=operation_id,
                    attempt_id=f"{operation_id}-attempt-{attempt_index}",
                    message_id=message_id,
                    status=status,
                    provider=provider,
                    model=model,
                    pydantic_usage=usage,
                    stage=stage,
                    action="chat",
                    latency_ms=latency_ms,
                )
                if row:
                    recorded.append(row)
            # Fallback: aggregated run usage when no per-message usage was found.
            if not recorded and getattr(result, "usage", None) is not None:
                row = self.record_api_attempt(
                    operation_id=operation_id,
                    attempt_id=f"{operation_id}-run",
                    message_id=message_id,
                    status=status,
                    pydantic_usage=result.usage,
                    stage=stage,
                    action="chat",
                    latency_ms=latency_ms,
                )
                if row:
                    recorded.append(row)
            if not recorded:
                row = self.record_api_attempt(
                    operation_id=operation_id,
                    attempt_id=f"{operation_id}-unknown",
                    message_id=message_id,
                    status=status,
                    stage=stage,
                    action="chat",
                    latency_ms=latency_ms,
                )
                if row:
                    recorded.append(row)
        except Exception:
            return recorded
        return recorded

    def aggregate_operation(self, operation_id: str) -> dict[str, Any]:
        return self._aggregate(self.ledger.for_operation(operation_id), scope={"operation_id": operation_id})

    def aggregate_session(self) -> dict[str, Any]:
        return self._aggregate(self.ledger.for_session(), scope={"session_id": self.session_id})

    def dashboard(self) -> dict[str, Any]:
        """Phase 1 Health → AI Efficiency payload with honest empty/partial states."""
        try:
            summary = self.aggregate_session()
            events = self.ledger.for_session()
            return {
                "title": "Rune Efficiency",
                "subtitle": "API usage and calculated cost for this session. Savings require a baseline (Phase 2).",
                "demo_mode": self.demo_mode,
                "empty": len(events) == 0,
                "empty_message": "No usage recorded yet. AI requests will appear here.",
                "catalog_id": self.catalog.catalog_id,
                "currency": self.catalog.currency,
                "summary": summary,
                "events": events[-100:],
                "preferences": {
                    "show_usage_details": self.show_usage_details,
                    "show_session_cost": self.show_session_cost,
                },
                "known_exclusions": [
                    "No Rune context-reduction baseline in Phase 1 — savings % unavailable.",
                    "Calculated cost uses the configured price catalog, not the provider invoice.",
                    "Local toolbelt actions show $0 AI cost only when tagged local.",
                ],
            }
        except Exception:
            return {
                "title": "Rune Efficiency",
                "empty": True,
                "empty_message": "No usage recorded yet. AI requests will appear here.",
                "error": "efficiency_unavailable",
            }

    def message_footer(self, operation_id: str) -> dict[str, Any]:
        """Collapsed + expanded chat usage footer payload for one operation/message."""
        agg = self.aggregate_operation(operation_id)
        calculated = agg.get("calculated_cost")
        savings_pct = agg.get("savings_pct")
        coverage = agg.get("coverage")
        collapsed = {
            "visible": self.show_usage_details,
            "calculated_cost_label": f"${calculated}" if calculated is not None else "Pricing unavailable",
            "savings_label": (
                f"{float(savings_pct) * 100:.1f}% est. saved"
                if savings_pct is not None
                else None
            ),
            "pending": coverage == "pending",
            "local_only": agg.get("api_attempts", 0) == 0 and agg.get("local_operations", 0) > 0,
        }
        if collapsed["local_only"]:
            collapsed["calculated_cost_label"] = "Local execution · No AI call"
            collapsed["savings_label"] = None
        return {"collapsed": collapsed, "details": agg, "preferences": {"show_usage_details": self.show_usage_details}}

    def session_cost_label(self) -> dict[str, Any]:
        agg = self.aggregate_session()
        cost = agg.get("calculated_cost")
        # Only claim No AI when coverage is truly local_only (every local row verified $0;
        # no billed shells with cost None mixed in).
        local_only = agg.get("coverage") == "local_only"
        if local_only and cost is not None:
            # Compact $0 for verified no-AI sessions (aggregate still keeps .4f money strings).
            display = "0" if Decimal(str(cost)) == 0 else str(cost)
            label = f"Session: ${display} · No AI"
        elif cost is not None:
            label = f"Session: ${cost}"
        else:
            label = "Session: Pricing unavailable"
        return {
            "visible": self.show_session_cost,
            "label": label,
            "has_cost": cost is not None,
            "local_only": local_only,
            "empty": agg.get("request_count", 0) == 0 and agg.get("local_operations", 0) == 0,
            "empty_label": "Session: —",
            "demo_mode": self.demo_mode,
        }

    def _aggregate(self, events: list[dict[str, Any]], *, scope: dict[str, Any]) -> dict[str, Any]:
        api_events = [e for e in events if e.get("event_kind") == "api_attempt"]
        local_events = [e for e in events if e.get("event_kind") == "local_operation"]
        input_total = 0
        output_total = 0
        cache_read = 0
        cache_write = 0
        uncached = 0
        cost_sum = Decimal("0")
        cost_known = 0
        cost_missing = 0
        baseline_sum = Decimal("0")
        baseline_known = 0
        savings_sum = Decimal("0")
        savings_known = 0
        incomplete = False
        for event in api_events:
            usage = event.get("usage") or {}
            for key, bucket in (
                ("input_total_tokens", "input"),
                ("output_total_tokens", "output"),
                ("cache_read_tokens", "cache_read"),
                ("cache_write_tokens", "cache_write"),
                ("input_uncached_tokens", "uncached"),
            ):
                val = usage.get(key)
                if val is None:
                    if (event.get("completeness") or {}).get("missing_usage"):
                        incomplete = True
                    continue
                if bucket == "input":
                    input_total += int(val)
                elif bucket == "output":
                    output_total += int(val)
                elif bucket == "cache_read":
                    cache_read += int(val)
                elif bucket == "cache_write":
                    cache_write += int(val)
                elif bucket == "uncached":
                    uncached += int(val)
            costs = event.get("costs") or {}
            calc = costs.get("calculated_cost")
            if calc is None or (event.get("completeness") or {}).get("missing_prices"):
                cost_missing += 1
                incomplete = True
            else:
                cost_sum += Decimal(str(calc))
                cost_known += 1
            base = costs.get("baseline_cost")
            if base is not None:
                baseline_sum += Decimal(str(base))
                baseline_known += 1
            total_sav = costs.get("total_savings")
            if total_sav is not None:
                savings_sum += Decimal(str(total_sav))
                savings_known += 1

        calculated_cost = _money_str(cost_sum) if cost_known else None
        if cost_known and cost_missing:
            coverage = "partial"
        elif cost_known:
            coverage = "complete"
        elif api_events:
            coverage = "unknown_pricing" if any(
                (e.get("usage") or {}).get("usage_source") == "provider_reported" for e in api_events
            ) else "unavailable"
        else:
            coverage = "empty"

        # Verified local/unbilled toolbelt rows carry calculated_cost "0". Fold them into the
        # session total so local-only sessions show $0 / No AI — not "Pricing unavailable".
        local_cost_sum = Decimal("0")
        local_cost_known = 0
        local_cost_missing = 0
        for event in local_events:
            calc = (event.get("costs") or {}).get("calculated_cost")
            if calc is None:
                local_cost_missing += 1
            else:
                local_cost_sum += Decimal(str(calc))
                local_cost_known += 1
        if not api_events and local_events:
            if local_cost_known and not local_cost_missing:
                calculated_cost = _money_str(local_cost_sum)
                coverage = "local_only"
            elif local_cost_missing:
                # Billed hybrid/AI shells leave cost None — do not sum verified $0 rows into a
                # fake complete session total (would look like No AI).
                calculated_cost = None
                coverage = "partial"
            else:
                calculated_cost = None
                coverage = "unavailable"
        elif api_events and local_cost_known and calculated_cost is not None:
            calculated_cost = _money_str(Decimal(str(calculated_cost)) + local_cost_sum)

        savings_pct = None
        if baseline_known and baseline_sum != 0 and savings_known:
            savings_pct = str(savings_sum / baseline_sum)

        return {
            **scope,
            "request_count": len(api_events),
            "api_attempts": len(api_events),
            "local_operations": len(local_events),
            "input_total_tokens": input_total if api_events else None,
            "output_total_tokens": output_total if api_events else None,
            "cache_read_tokens": cache_read if api_events else None,
            "cache_write_tokens": cache_write if api_events else None,
            "input_uncached_tokens": uncached if api_events else None,
            "calculated_cost": calculated_cost,
            "pricing_incomplete": cost_missing > 0,
            "coverage": coverage,
            "incomplete": incomplete,
            "baseline_cost": _money_str(baseline_sum) if baseline_known else None,
            "total_savings": _money_str(savings_sum) if savings_known else None,
            "savings_pct": savings_pct,
            "currency": self.catalog.currency,
            "events": events,
        }
