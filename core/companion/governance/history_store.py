"""Durable Change Log per connected file (History stage).

Layout under the app data root (same root as audit/snapshots):

    {data_root}/history/{file_key}/ledger.json

`file_key` is the workspace / connected-file id (shell `--file-key`, or the
workbench project id such as `contoso-sales`). Keys are slug-sanitized so a
path segment cannot escape the history folder.

Limits:
- At most ``MAX_HISTORY_PER_FILE`` (200) changes per file; oldest dropped on save.
- Contoso demo seed is **not** written here — the UI uses the seed only when
  this file is missing or empty.
- Diff / expression bodies are stored for the product Change Log (R-11 Contoso /
  illustrative offline data). Redaction policy for enterprise export is separate.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

MAX_HISTORY_PER_FILE = 200
HISTORY_SCHEMA_VERSION = 1

_SAFE_KEY = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,120}$")


def sanitize_file_key(file_key: str) -> str:
    """Return a single-segment key safe for a directory name."""
    key = (file_key or "").strip() or "default"
    if not _SAFE_KEY.match(key):
        # Collapse anything else to a stable slug (no path separators).
        cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", key).strip("-._")
        key = (cleaned[:120] or "default")
    if key in {".", ".."}:
        return "default"
    return key


class HistoryStore:
    """Load / replace the Change Log JSON for one connected file."""

    def __init__(self, root: Path | str, *, max_per_file: int = MAX_HISTORY_PER_FILE) -> None:
        self.root = Path(root)
        self.max_per_file = max_per_file
        self.root.mkdir(parents=True, exist_ok=True)

    def dir_for(self, file_key: str) -> Path:
        key = sanitize_file_key(file_key)
        path = self.root / "history" / key
        path.mkdir(parents=True, exist_ok=True)
        return path

    def path_for(self, file_key: str) -> Path:
        return self.dir_for(file_key) / "ledger.json"

    def exists(self, file_key: str) -> bool:
        return self.path_for(file_key).is_file()

    def load(self, file_key: str) -> list[dict[str, Any]]:
        path = self.path_for(file_key)
        if not path.is_file():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(payload, dict):
            return []
        changes = payload.get("changes")
        if not isinstance(changes, list):
            return []
        return [c for c in changes if isinstance(c, dict)]

    def save(self, file_key: str, changes: list[dict[str, Any]]) -> dict[str, Any]:
        """Replace the ledger. Newest-first lists are capped at ``max_per_file``."""
        key = sanitize_file_key(file_key)
        cleaned: list[dict[str, Any]] = [c for c in changes if isinstance(c, dict)]
        if len(cleaned) > self.max_per_file:
            cleaned = cleaned[: self.max_per_file]
        path = self.path_for(key)
        payload = {
            "schema_version": HISTORY_SCHEMA_VERSION,
            "file_key": key,
            "changes": cleaned,
        }
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        return {
            "ok": True,
            "file_key": key,
            "count": len(cleaned),
            "path": str(path),
            "max_per_file": self.max_per_file,
        }
