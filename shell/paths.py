"""Where bundled interface files live: next to the repo, or inside a PyInstaller build (sys._MEIPASS)."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def resource_dir() -> Path:
    """Root for bundled files: the repo root from source, or PyInstaller's extract dir when frozen."""
    return Path(getattr(sys, "_MEIPASS", REPO))


def interface_dist() -> Path:
    """Built pages under interface/dist (chat/, editor/, workbench/)."""
    return resource_dir() / "interface" / "dist"
