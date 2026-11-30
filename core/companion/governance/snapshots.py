"""Durable pre-change snapshots for undo (feature list §12, brief §9).

One folder per `file_key` under `snapshots/`. Each change is a JSON file plus an ordered index
line. Cap is 50 per file.

Eviction rules (B-11):
- Never delete a `change_id` listed in `protect` (in-flight undo target).
- Prefer evicting informational undo snapshots (`operation == "undo"`, `undoable=False`) before
  any user-undoable applied-family record, so undo-of-undo rows do not starve History.
- Among the chosen class, oldest `created_at` goes first. Reverted records are already inactive.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_SNAPSHOTS_PER_FILE = 50

def file_key_from_connection(*, server_name: str = "", database_name: str = "",
                             connection_string: str = "") -> str:
    """Stable id for the open Desktop model until the bridge supplies a path."""
    material = connection_string or f"{server_name}|{database_name}"
    if not material or material == "|":
        material = "default"
    digest = hashlib.sha256(material.encode()).hexdigest()[:16]
    return f"conn-{digest}"


@dataclass
class SnapshotStore:
    """On-disk change records: take / get / list / mark / evict."""

    root: Path
    file_key: str = "default"
    max_per_file: int = MAX_SNAPSHOTS_PER_FILE
    _memory: list[dict[str, Any]] = field(default_factory=list, repr=False)
    _protect: set[str] = field(default_factory=set, repr=False)

    def __post_init__(self) -> None:
        self.root = Path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)

    def protect(self, *change_ids: str) -> None:
        """Pin change ids so `_evict` cannot delete them (in-flight undo)."""
        self._protect.update(cid for cid in change_ids if cid)

    def unprotect(self, *change_ids: str) -> None:
        self._protect.difference_update(cid for cid in change_ids if cid)

    def _dir(self, file_key: str | None = None) -> Path:
        key = file_key or self.file_key
        path = self.root / "snapshots" / key
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _index_path(self, file_key: str | None = None) -> Path:
        return self._dir(file_key) / "index.jsonl"

    def _record_path(self, change_id: str, file_key: str | None = None) -> Path:
        return self._dir(file_key) / f"{change_id}.json"

    def take(self, *, tool: str, operation: Any, args: dict[str, Any], call_id: str = "",
             before: list[dict[str, Any]] | None = None, reverse_plan: dict[str, Any] | None = None,
             targets: list[dict[str, Any]] | None = None, undoable: bool = True,
             reason: str = "", status: str = "applied", file_key: str | None = None,
             args_digest: str = "", protect: set[str] | frozenset[str] | None = None) -> dict[str, Any]:
        """Persist one pre-change record and return it. Evicts when over the per-file cap."""
        key = file_key or self.file_key
        change_id = str(uuid.uuid4())
        record: dict[str, Any] = {
            "change_id": change_id,
            "file_key": key,
            "call_id": call_id,
            "tool": tool,
            "operation": operation,
            "args_digest": args_digest,
            "targets": targets or [],
            "before": before or [],
            "reverse_plan": reverse_plan or {},
            "undoable": undoable,
            "reason": reason,
            "created_at": time.time(),
            # pending | applied | confirmed | unconfirmed | failed | reverted | no_auto_undo
            "status": status,
            "args": dict(args),
        }
        path = self._record_path(change_id, key)
        path.write_text(json.dumps(record, default=str), encoding="utf-8")
        with self._index_path(key).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({
                "change_id": change_id,
                "created_at": record["created_at"],
                "tool": tool,
                "operation": operation,
                "status": status,
                "undoable": undoable,
                "targets": record["targets"],
            }, default=str) + "\n")
            handle.flush()
        self._memory.append(record)
        pinned = set(self._protect)
        if protect:
            pinned.update(protect)
        self._evict(key, protect=pinned)
        return record

    def get(self, change_id: str, *, file_key: str | None = None) -> dict[str, Any] | None:
        key = file_key or self.file_key
        path = self._record_path(change_id, key)
        if not path.exists():
            # Wrong file_key: refuse by returning None even if another folder has it.
            if file_key is not None:
                return None
            # Search only this store's folders when no key was forced.
            for folder in (self.root / "snapshots").glob("*"):
                candidate = folder / f"{change_id}.json"
                if candidate.exists():
                    return None  # exists under another file_key — caller must pass the right one
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def require(self, change_id: str, *, file_key: str) -> dict[str, Any]:
        record = self.get(change_id, file_key=file_key)
        if record is None:
            raise KeyError(f"change {change_id!r} not found for file_key {file_key!r}")
        return record

    def list(self, file_key: str | None = None) -> list[dict[str, Any]]:
        key = file_key or self.file_key
        index = self._index_path(key)
        if not index.exists():
            return []
        rows: list[dict[str, Any]] = []
        for line in index.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                break
        # Prefer full records when present (status may have been updated). Dedupe by change_id.
        by_id: dict[str, dict[str, Any]] = {}
        order: list[str] = []
        for row in rows:
            if row.get("kind") == "status":
                # Status lines only refresh an existing record's view.
                cid = row.get("change_id")
                if cid and cid in by_id:
                    full = self.get(cid, file_key=key)
                    if full is not None:
                        by_id[cid] = full
                continue
            cid = row["change_id"]
            full = self.get(cid, file_key=key)
            if full is None:
                continue  # evicted from disk
            if cid not in by_id:
                order.append(cid)
            by_id[cid] = full
        return [by_id[cid] for cid in order if cid in by_id]

    def mark(self, change_id: str, *, status: str, file_key: str | None = None,
             extra: dict[str, Any] | None = None) -> dict[str, Any]:
        key = file_key or self.file_key
        record = self.require(change_id, file_key=key)
        record["status"] = status
        if extra:
            record.update(extra)
        self._record_path(change_id, key).write_text(json.dumps(record, default=str), encoding="utf-8")
        # Append a status line so the index history stays append-only; list() reads the file.
        with self._index_path(key).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({
                "change_id": change_id,
                "created_at": time.time(),
                "status": status,
                "kind": "status",
            }) + "\n")
        for item in self._memory:
            if item.get("change_id") == change_id:
                item["status"] = status
                if extra:
                    item.update(extra)
        return record

    def would_evict(self, file_key: str | None = None, *,
                    protect: set[str] | frozenset[str] | None = None,
                    adding: int = 1) -> list[str]:
        """Change ids that would be removed if `adding` more active records were inserted now."""
        key = file_key or self.file_key
        pinned = set(self._protect)
        if protect:
            pinned.update(protect)
        active = self._active_records(key)
        overflow = len(active) + adding - self.max_per_file
        if overflow <= 0:
            return []
        victims = self._eviction_candidates(active, protect=pinned)
        return [v["change_id"] for v in victims[:overflow]]

    def _active_records(self, file_key: str) -> list[dict[str, Any]]:
        records = [r for r in self.list(file_key) if r.get("kind") != "status"]
        by_id: dict[str, dict[str, Any]] = {}
        for row in records:
            by_id[row["change_id"]] = row
        # Reverted records are inactive for the cap; everything else (including failed) counts.
        return [r for r in by_id.values() if r.get("status") != "reverted"]

    @staticmethod
    def _is_informational_undo(record: dict[str, Any]) -> bool:
        return record.get("operation") == "undo" and not record.get("undoable", True)

    def _eviction_candidates(self, active: list[dict[str, Any]], *,
                             protect: set[str]) -> list[dict[str, Any]]:
        """Oldest informational undo snapshots first, then oldest other unprotected records."""
        eligible = [r for r in active if r.get("change_id") not in protect]
        informational = [r for r in eligible if self._is_informational_undo(r)]
        others = [r for r in eligible if not self._is_informational_undo(r)]
        informational.sort(key=lambda r: r.get("created_at") or 0)
        others.sort(key=lambda r: r.get("created_at") or 0)
        return informational + others

    def _evict(self, file_key: str, *, protect: set[str] | None = None) -> None:
        pinned = set(self._protect)
        if protect:
            pinned.update(protect)
        active = self._active_records(file_key)
        active.sort(key=lambda r: r.get("created_at") or 0)
        while len(active) > self.max_per_file:
            candidates = self._eviction_candidates(active, protect=pinned)
            if not candidates:
                break  # only protected records remain; refuse to delete them
            victim = candidates[0]
            active = [r for r in active if r.get("change_id") != victim["change_id"]]
            path = self._record_path(victim["change_id"], file_key)
            if path.exists():
                path.unlink()
            self._memory = [m for m in self._memory if m.get("change_id") != victim["change_id"]]
