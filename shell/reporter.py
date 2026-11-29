"""Append JSON lines to a report file a measuring script can watch."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


class Reporter:
    def __init__(self, path: Path | None) -> None:
        self.path = path

    def emit(self, kind: str, payload: dict[str, Any]) -> None:
        line = f"{kind} {json.dumps(payload)}\n"
        if self.path:
            with self.path.open("a", encoding="utf-8") as out:
                out.write(line)
        elif sys.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
