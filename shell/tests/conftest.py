"""Shell tests import the package from the repo root; core stays on sys.path via pytest.ini pythonpath."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "core"
for folder in (ROOT, CORE):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
