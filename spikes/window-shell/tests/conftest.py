"""Shared pytest setup for the window-shell spike."""

import os

# Pydantic AI prints a promotional console banner in terminals; it is cosmetic (no network calls).
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
