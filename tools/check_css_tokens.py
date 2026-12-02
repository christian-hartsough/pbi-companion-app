#!/usr/bin/env python3
"""Fail when interface CSS uses raw colors outside the Arcane token file.

Canonical colors live in ``interface/shared/tokens.css`` as ``--rune-*``
custom properties. Other ``interface/**/*.css`` files should reference those
tokens (``var(--rune-…)``), not hex / rgb / hsl literals.

Exceptions are deliberate and listed in ``tools/css_raw_color_allowlist.txt``.
Prefer adding a token over growing the allowlist.

Usage:
    python tools/check_css_tokens.py
    python3 tools/check_css_tokens.py

Exits 0 when clean, 1 when raw colors are found without an allowlist entry.
Standard library only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INTERFACE = REPO_ROOT / "interface"
TOKENS = INTERFACE / "shared" / "tokens.css"
ALLOWLIST = REPO_ROOT / "tools" / "css_raw_color_allowlist.txt"

# Hex (#rgb, #rrggbb, #rrggbbaa), rgb/rgba, hsl/hsla — not keywords like transparent.
COLOR_RE = re.compile(
    r"""
    \#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b
    |
    rgba?\([^)]*\)
    |
    hsla?\([^)]*\)
    """,
    re.VERBOSE,
)
COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
SKIP_DIR_NAMES = {".git", "node_modules", "dist", ".venv", "venv"}


def normalize_color(raw: str) -> str:
    """Lowercase and collapse whitespace so allowlist lines stay stable."""
    text = raw.strip().lower()
    text = re.sub(r"\s+", " ", text)
    text = text.replace(", ", ",")
    return text


def strip_comments(css: str) -> str:
    return COMMENT_RE.sub("", css)


def load_allowlist(path: Path) -> list[tuple[str, str, str]]:
    """Return (rel_path, color_or_star, reason) rows."""
    if not path.is_file():
        return []
    rows: list[tuple[str, str, str]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = [p.strip() for p in stripped.split("|")]
        if len(parts) < 3:
            raise SystemExit(
                f"{path.relative_to(REPO_ROOT)}:{line_no}: "
                "expected path|color-or-*|reason"
            )
        rel, color, reason = parts[0], parts[1], "|".join(parts[2:]).strip()
        rows.append((rel.replace("\\", "/"), normalize_color(color) if color != "*" else "*", reason))
    return rows


def is_allowed(
    rel: str,
    color: str,
    allowlist: list[tuple[str, str, str]],
) -> bool:
    norm = normalize_color(color)
    for path, allowed_color, _reason in allowlist:
        if path != rel:
            continue
        if allowed_color == "*" or allowed_color == norm:
            return True
    return False


def iter_css_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*.css")):
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        files.append(path)
    return files


def find_raw_colors(css_text: str) -> list[tuple[int, str]]:
    """Return (1-based line, color literal) for each raw color outside comments."""
    cleaned = strip_comments(css_text)
    # Map cleaned offsets back to original lines approximately via parallel scan:
    # comments removed change offsets, so scan original with comment awareness.
    findings: list[tuple[int, str]] = []
    in_comment = False
    line_no = 1
    i = 0
    n = len(css_text)
    while i < n:
        if not in_comment and css_text.startswith("/*", i):
            in_comment = True
            i += 2
            continue
        if in_comment:
            if css_text.startswith("*/", i):
                in_comment = False
                i += 2
            else:
                if css_text[i] == "\n":
                    line_no += 1
                i += 1
            continue
        if css_text[i] == "\n":
            line_no += 1
            i += 1
            continue
        match = COLOR_RE.match(css_text, i)
        if match:
            findings.append((line_no, match.group(0)))
            i = match.end()
            continue
        i += 1
    return findings


def check() -> list[str]:
    if not TOKENS.is_file():
        return [f"missing token file: {TOKENS.relative_to(REPO_ROOT)}"]
    allowlist = load_allowlist(ALLOWLIST)
    problems: list[str] = []
    for path in iter_css_files(INTERFACE):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if path.resolve() == TOKENS.resolve():
            continue  # literals belong here
        text = path.read_text(encoding="utf-8")
        for line_no, color in find_raw_colors(text):
            if is_allowed(rel, color, allowlist):
                continue
            problems.append(
                f"{rel}:{line_no}: raw color {color!r} — "
                "use var(--rune-…) from interface/shared/tokens.css "
                f"or add an allowlist row in {ALLOWLIST.relative_to(REPO_ROOT).as_posix()}"
            )
    return problems


def main() -> int:
    problems = check()
    if problems:
        print("\n".join(problems))
        print(f"{len(problems)} raw CSS color(s) outside tokens (not allowlisted)")
        return 1
    print("CSS token check passed (no unallowlisted raw colors in interface/)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
