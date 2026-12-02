"""Versioned price catalog and immutable snapshots applied to each call."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from .types import money

# Bundled example catalog (acceptance fixture rates). Product overrides load from data root / config.
_REPO_EXAMPLE = Path(__file__).resolve().parents[3] / "config" / "pricing" / "catalog.example.json"


@dataclass(frozen=True)
class ModelRates:
    provider: str
    model: str
    effective_from: date
    effective_to: date | None
    standard_input_per_mtok: Decimal
    cache_read_per_mtok: Decimal | None
    cache_write_per_mtok: Decimal | None
    cache_write_1h_per_mtok: Decimal | None
    output_per_mtok: Decimal
    other_fees: Decimal
    notes: str | None = None

    def matches(self, provider: str, model: str, on: date) -> bool:
        if self.provider != provider or self.model != model:
            return False
        if on < self.effective_from:
            return False
        if self.effective_to is not None and on > self.effective_to:
            return False
        return True


@dataclass(frozen=True)
class PriceSnapshot:
    """Immutable rates applied to one call. Stored with the ledger event."""

    snapshot_id: str
    catalog_id: str
    currency: str
    provider: str
    model: str
    standard_input_per_mtok: Decimal
    cache_read_per_mtok: Decimal | None
    cache_write_per_mtok: Decimal | None
    cache_write_1h_per_mtok: Decimal | None
    output_per_mtok: Decimal
    other_fees: Decimal
    verified_date: str | None = None
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "catalog_id": self.catalog_id,
            "currency": self.currency,
            "provider": self.provider,
            "model": self.model,
            "standard_input_per_mtok": str(self.standard_input_per_mtok),
            "cache_read_per_mtok": None if self.cache_read_per_mtok is None else str(self.cache_read_per_mtok),
            "cache_write_per_mtok": None if self.cache_write_per_mtok is None else str(self.cache_write_per_mtok),
            "cache_write_1h_per_mtok": None if self.cache_write_1h_per_mtok is None else str(self.cache_write_1h_per_mtok),
            "output_per_mtok": str(self.output_per_mtok),
            "other_fees": str(self.other_fees),
            "verified_date": self.verified_date,
            "source": self.source,
        }


class PriceCatalog:
    """Configurable rates. Lookups return a snapshot; historical events keep their own snapshot ids."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.catalog_id = str(document.get("catalog_id") or "unnamed")
        self.currency = str(document.get("currency") or "USD")
        self.source = document.get("source")
        self.verified_date = document.get("verified_date")
        self.models: list[ModelRates] = []
        for row in document.get("models") or []:
            self.models.append(ModelRates(
                provider=str(row["provider"]),
                model=str(row["model"]),
                effective_from=date.fromisoformat(str(row["effective_from"])),
                effective_to=date.fromisoformat(str(row["effective_to"])) if row.get("effective_to") else None,
                standard_input_per_mtok=money(row["standard_input_per_mtok"]),
                cache_read_per_mtok=None if row.get("cache_read_per_mtok") is None else money(row["cache_read_per_mtok"]),
                cache_write_per_mtok=None if row.get("cache_write_per_mtok") is None else money(row["cache_write_per_mtok"]),
                cache_write_1h_per_mtok=(
                    None if row.get("cache_write_1h_per_mtok") is None else money(row["cache_write_1h_per_mtok"])
                ),
                output_per_mtok=money(row["output_per_mtok"]),
                other_fees=money(row.get("other_fees") or "0"),
                notes=row.get("notes"),
            ))

    @classmethod
    def from_path(cls, path: Path | str) -> PriceCatalog:
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def example_fixture(cls) -> PriceCatalog:
        """Acceptance-fixture catalog (§6.2). Never seed real usage with these dollars outside tests/demo."""
        return cls.from_path(_REPO_EXAMPLE)

    @classmethod
    def load_default(cls, *, data_root: Path | str | None = None) -> PriceCatalog:
        """Prefer `data_root/pricing/catalog.json`, else the repo example (explicitly fixture rates)."""
        if data_root is not None:
            override = Path(data_root) / "pricing" / "catalog.json"
            if override.is_file():
                return cls.from_path(override)
        if _REPO_EXAMPLE.is_file():
            return cls.example_fixture()
        return cls({"catalog_id": "empty", "currency": "USD", "models": []})

    def snapshot_for(self, provider: str, model: str, *, on: date | None = None) -> PriceSnapshot | None:
        day = on or date.today()
        match = next((m for m in self.models if m.matches(provider, model, day)), None)
        if match is None:
            return None
        snap_id = f"{self.catalog_id}:{provider}:{model}:{match.effective_from.isoformat()}"
        return PriceSnapshot(
            snapshot_id=snap_id,
            catalog_id=self.catalog_id,
            currency=self.currency,
            provider=provider,
            model=model,
            standard_input_per_mtok=match.standard_input_per_mtok,
            cache_read_per_mtok=match.cache_read_per_mtok,
            cache_write_per_mtok=match.cache_write_per_mtok,
            cache_write_1h_per_mtok=match.cache_write_1h_per_mtok,
            output_per_mtok=match.output_per_mtok,
            other_fees=match.other_fees,
            verified_date=str(self.verified_date) if self.verified_date else None,
            source=str(self.source) if self.source else None,
        )
