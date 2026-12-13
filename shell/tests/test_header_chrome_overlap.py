"""Geometry regression: Rune band children must not overlap at narrow widths (B-14).

Needs Playwright + Chromium. CI installs them on the shell-offline job. Locally:
  pip install playwright && python -m playwright install chromium
  cd interface && npm ci && npm run build
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DIST = REPO / "interface" / "dist" / "workbench"

# Sampled across the reported 900–1300 band, DPI scales, long/short names, themes.
CASES = [
    (900, 1.0, "Throwaway Model", "dark"),
    (990, 1.0, "Throwaway Model", "dark"),
    (990, 1.25, "Throwaway Model", "dark"),
    (990, 1.5, "Throwaway Model", "light"),
    (990, 1.25, "Contoso Sales Analytics Quarterly Review Long Name", "dark"),
    (1000, 1.0, "Throwaway Model", "dark"),
    (1100, 1.25, "Throwaway Model", "dark"),
    (1100, 1.5, "Contoso Sales Analytics Quarterly Review Long Name", "light"),
    (1200, 1.0, "Throwaway Model", "dark"),
    (1200, 1.25, "Contoso Sales Analytics Quarterly Review Long Name", "dark"),
    (1241, 1.25, "Throwaway Model", "dark"),
    (1300, 1.0, "Contoso Sales Analytics Quarterly Review Long Name", "dark"),
    (1300, 1.5, "Throwaway Model", "light"),
]


def _ensure_built() -> None:
    index = DIST / "index.html"
    css = DIST / "workbench.css"
    if index.is_file() and css.is_file() and "band-hide-word" in css.read_text(encoding="utf-8"):
        return
    subprocess.run(["npm", "ci"], cwd=REPO / "interface", check=True)
    subprocess.run(["npm", "run", "build"], cwd=REPO / "interface", check=True)


@pytest.fixture(scope="module")
def playwright_chromium():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright

    _ensure_built()
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001 — missing browser binary
            pytest.skip(f"Chromium not installed for Playwright: {exc}")
        yield browser
        browser.close()


def _open_workbench(page, file_name: str, theme: str) -> None:
    page.goto(DIST.joinpath("index.html").as_uri())
    page.wait_for_function("() => window.workbench && typeof window.workbench.configure === 'function'")
    page.evaluate(
        """({fileName, theme}) => {
          document.documentElement.setAttribute('data-theme', theme);
          window.workbench.configure({
            splashThresholdMs: 0,
            skipLaunch: true,
            demo: true,
            openProjects: [
              {id: 'throwaway-model', name: fileName, path: 'C:\\\\Users\\\\contoso\\\\Throwaway.pbip'},
              {id: 'contoso-sales', name: 'Contoso Sales', path: 'C:\\\\Users\\\\contoso\\\\Contoso.pbip'},
            ],
          });
          if (typeof window.workbench.exitTakeover === 'function') {
            window.workbench.exitTakeover();
          }
        }""",
        {"fileName": file_name, "theme": theme},
    )
    page.wait_for_selector("#workbench-chrome:not([hidden]) .rune-band")
    page.wait_for_timeout(120)
    page.wait_for_function(
        """() => {
          const band = document.querySelector('.rune-band');
          return !!(band && band.dataset.bandDensity);
        }"""
    )


def _measure(page) -> dict:
    return page.evaluate(
        """() => {
          const pill = document.getElementById('session-connection');
          const nav = document.querySelector('.stage-nav');
          const a = pill.getBoundingClientRect();
          const b = nav.getBoundingClientRect();
          const ox = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
          const oy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
          return {
            overlap: ox * oy,
            gap: b.left - a.right,
            density: document.querySelector('.rune-band')?.dataset.bandDensity || null,
            innerWidth: window.innerWidth,
            dpr: window.devicePixelRatio,
          };
        }"""
    )


@pytest.mark.parametrize("width,dpr,name,theme", CASES)
def test_header_chrome_children_do_not_overlap(playwright_chromium, width, dpr, name, theme):
    context = playwright_chromium.new_context(
        viewport={"width": width, "height": 720},
        device_scale_factor=dpr,
    )
    page = context.new_page()
    try:
        _open_workbench(page, name, theme)
        m = _measure(page)
        assert m["overlap"] == 0, m
        assert m["gap"] >= 16, m
        assert m["density"] in ("full", "hide-word", "compact", "tight"), m
    finally:
        context.close()


def test_header_chrome_markup_keeps_custom_caret():
    """Structural pin so a rebuild cannot drop the in-pill caret shell."""
    _ensure_built()
    html = (DIST / "index.html").read_text(encoding="utf-8")
    css = (DIST / "workbench.css").read_text(encoding="utf-8")
    assert 'class="session-file-shell"' in html
    assert "session-file-caret" in html
    assert "container-type: inline-size" in css
    assert "band-hide-word" in css
    assert ".dock-head" in css
    # Guard the Bugbot lesson from #33: do not scroll-clip dock menus.
    dock = css.split(".dock-head")[1].split("}")[0]
    assert "overflow-x: auto" not in dock
