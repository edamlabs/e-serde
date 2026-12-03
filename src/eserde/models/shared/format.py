"""Supported structured data formats.

Lives in `models/shared` because the adapters, the ports and the logic all name it.

Serves 4 entities: compat, logic, main, providers/adapters.
"""

from __future__ import annotations

from enum import StrEnum, auto


class Format(StrEnum):
    """Canonical format identifier. Maps 1:1 to a codec in the default registry."""

    JSON = auto()
    JSONC = auto()
    YAML = auto()
    TOML = auto()
    INI = auto()
    CSV = auto()
    TSV = auto()
