#!/usr/bin/env python3
"""Check that every test in the repo is documented in docs/testing/README.md, and nothing there is stale.

Finds every `test_*.py` file in the repo (skipping virtual environments and dependency folders),
collects its top-level `test_*` functions, and checks two things:

1. Each test function is named in the catalog (in backticks).
2. Each `test_*` name in the catalog still exists in the code.

Usage:
    python tools/check_test_catalog.py

Exits 0 when the catalog matches the code, 1 otherwise. Standard library only.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG = REPO_ROOT / "docs" / "testing" / "README.md"
SKIP_PARTS = {".git", ".venv", "venv", "node_modules", "site-packages", "__pycache__"}


def test_functions() -> dict[str, Path]:
    """Every top-level test function name in the repo, mapped to the file that defines it."""
    found: dict[str, Path] = {}
    for path in sorted(REPO_ROOT.rglob("test_*.py")):
        if SKIP_PARTS & set(path.relative_to(REPO_ROOT).parts):
            continue
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                found[node.name] = path.relative_to(REPO_ROOT)
    return found


def catalog_names() -> set[str]:
    """Every `test_*` name the catalog mentions in backticks."""
    return set(re.findall(r"`(test_[A-Za-z0-9_]+)`", CATALOG.read_text(encoding="utf-8")))


def main() -> int:
    if not CATALOG.exists():
        print(f"missing catalog: {CATALOG.relative_to(REPO_ROOT)}")
        return 1
    code = test_functions()
    documented = catalog_names()
    undocumented = sorted(set(code) - documented)
    stale = sorted(documented - set(code))
    for name in undocumented:
        print(f"not in the catalog: {name} ({code[name]})")
    for name in stale:
        print(f"in the catalog but not in the code: {name}")
    if undocumented or stale:
        return 1
    print(f"Test catalog complete: {len(code)} test functions documented")
    return 0


if __name__ == "__main__":
    sys.exit(main())
