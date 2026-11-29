"""Product chat/editor pages ship ADR-0006 CSP; markdown never emits navigable links."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from shell.chat import page_url, parse_args
from shell.editor import page_url as editor_page_url
from shell.editor import parse_args as editor_parse_args
from shell.paths import REPO

CHAT_SRC = REPO / "interface" / "chat"
EDITOR_SRC = REPO / "interface" / "editor"
CSP_MARK = 'http-equiv="Content-Security-Policy"'
CONNECT_NONE = "connect-src 'none'"


@pytest.mark.parametrize("path", [
    CHAT_SRC / "index.html",
    CHAT_SRC / "strict.html",
    EDITOR_SRC / "index.html",
    EDITOR_SRC / "strict.html",
])
def test_product_pages_declare_strict_csp(path: Path):
    html = path.read_text(encoding="utf-8")
    assert CSP_MARK in html
    assert CONNECT_NONE in html
    assert "script-src 'self'" in html


def test_shell_defaults_to_strict_csp_page():
    chat = parse_args([])
    assert chat.page == "strict"
    assert page_url(chat).endswith("/strict.html")
    editor = editor_parse_args([])
    assert editor.page == "strict"
    assert editor_page_url(editor).endswith("/strict.html")


def test_markdown_source_forbids_anchor_tags_and_href():
    text = (CHAT_SRC / "src" / "markdown.ts").read_text(encoding="utf-8")
    assert 'FORBID_TAGS: ["a"]' in text or "FORBID_TAGS: ['a']" in text
    assert "FORBID_ATTR" in text and "href" in text
    assert "linkAsText" in text
    assert re.search(r"link\s*\([^)]*\)\s*\{[^}]*linkAsText", text, re.S)


def test_marked_link_renderer_emits_no_anchor(tmp_path: Path):
    """Offline regression: marked with our link rule never produces <a href> (prompt-injected URLs)."""
    script = CHAT_SRC / "check_markdown_safety.mjs"
    assert script.is_file()
    result = subprocess.run(
        ["node", str(script)],
        cwd=str(REPO / "interface"),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok" in result.stdout
