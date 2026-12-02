"""Supported structured data formats.

Lives in `models/shared` because the backends, the ports and the logic all name it.

Serves 3 entities: compat, logic, main.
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
