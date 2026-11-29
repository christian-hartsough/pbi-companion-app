#!/usr/bin/env python3
"""Check that every relative link and #anchor in the repo's Markdown resolves.

Anchors are computed the way GitHub renders headings (lowercase, punctuation
dropped, spaces to hyphens), plus explicit <a id="..."></a> anchors.

Usage:
    python tools/check_links.py            # checks the whole repo
    python tools/check_links.py some/dir   # checks one folder

Exits 0 when everything resolves, 1 otherwise. Standard library only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")   # [text](target)
HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")         # "## Heading"
ANCHOR_RE = re.compile(r'<a id="([^"]+)"></a>')     # explicit anchors


def anchors_in(path: Path) -> set[str]:
    """Return every anchor a Markdown file exposes, skipping fenced code blocks."""
    found: set[str] = set()
    in_fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if match := HEADING_RE.match(line):
            # GitHub slug: drop formatting characters and punctuation, lowercase, spaces to hyphens. Underscores stay,
            # as on GitHub (they are word characters there, as in `test_tool_governance.py`); B-06.
            text = re.sub(r"[`*]", "", match.group(1)).strip().lower()
            found.add(re.sub(r"[^\w\- ]", "", text).replace(" ", "-"))
        found.update(ANCHOR_RE.findall(line))
    return found


def check(root: Path) -> list[str]:
    """Return a list of human-readable problems; empty means all links resolve."""
    problems: list[str] = []
    cache: dict[Path, set[str]] = {}
    for md in sorted(root.rglob("*.md")):
        if any(part in {".git", "node_modules", ".venv", "venv"} for part in md.parts):
            continue
        for target in LINK_RE.findall(md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:")):
                continue  # external links are not checked here
            path_part, _, anchor = target.partition("#")
            dest = (md.parent / path_part).resolve() if path_part else md
            where = md.relative_to(REPO_ROOT)
            if not dest.exists():
                problems.append(f"{where} -> {target}: file not found")
            elif anchor and dest.suffix == ".md":
                if dest not in cache:
                    cache[dest] = anchors_in(dest)
                if anchor not in cache[dest]:
                    problems.append(f"{where} -> {target}: anchor not found")
    return problems


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO_ROOT
    problems = check(root)
    if problems:
        print("\n".join(problems))
        print(f"{len(problems)} broken link(s)")
        return 1
    print("All relative links and anchors resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main())
