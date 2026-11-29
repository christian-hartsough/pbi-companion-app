"""Shared pytest setup: run async tests on asyncio (anyio's pytest plugin ships with anyio)."""

import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"

# Pydantic AI prints a promotional console banner in terminals; it is cosmetic (no network calls).
import os

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
