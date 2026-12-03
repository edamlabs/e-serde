"""Fixtures for the format-preserving TOML document."""

from __future__ import annotations

from pathlib import Path

import pytest

RESOURCES = Path(__file__).resolve().parents[4] / "resources"


@pytest.fixture
def edit_text() -> str:
    return (RESOURCES / "edit.toml").read_text(encoding="utf-8")
