"""Canonical sample fixtures: the four structured formats must decode to one tree.

`sample.{json,jsonc,yaml,toml}` are the same rich config (every scalar type, big int,
floats, bools, empty/null collections, unicode, and strings that look like dates or
numbers). Cross-format equality is the strongest correctness signal the codecs agree;
TOML has no null type, so its tree legitimately omits `null_value` (per-format note).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from eserde import Format, dumps, load, loads

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable

RESOURCES = Path(__file__).resolve().parents[2] / "resources"

STRUCTURED = (Format.JSON, Format.JSONC, Format.YAML, Format.TOML)
NULL_PATH = ("types", "null_value")
TYPED_KEYS = ("meta", "settings", "entries")


def _sample(fmt: Format) -> dict[str, Jsonable]:
    match load(RESOURCES / f"sample.{fmt.value}", format=fmt):
        case dict() as tree:
            return tree
        case other:
            msg = f"sample.{fmt.value} decodes to {type(other).__name__}, not a mapping"
            raise TypeError(msg)


def _types(tree: dict[str, Jsonable]) -> dict[str, Jsonable]:
    match tree["types"]:
        case dict() as types:
            return types
        case _:
            raise AssertionError(tree)


def _without_null(tree: dict[str, Jsonable]) -> dict[str, Jsonable]:
    return {**tree, "types": {k: v for k, v in _types(tree).items() if k != "null_value"}}


@pytest.mark.parametrize("fmt", STRUCTURED)
async def test_sample_decodes_to_expected_types(fmt: Format) -> None:
    tree = _sample(fmt)
    assert tuple(sorted(tree)) == tuple(sorted(_sample(Format.JSON)))


async def test_sample_cross_format_equivalence() -> None:
    reference = _sample(Format.JSON)
    types = _types(reference)
    assert types["null_value"] is None
    bigint = types["bigint"]
    assert isinstance(bigint, int)
    assert bigint == 9_007_199_254_740_991
    assert isinstance(types["float_pi"], float)
    assert types["numeric_string"] == "123"
    assert types["date_like"] == "2024-01-15"
    for fmt in STRUCTURED:
        expected = _without_null(reference) if fmt is Format.TOML else reference
        assert _sample(fmt) == expected, fmt


async def test_sample_jsonc_carries_comments() -> None:
    text = (RESOURCES / "sample.jsonc").read_text(encoding="utf-8")
    assert "//" in text
    assert "/*" in text
    assert loads(text, format=Format.JSONC) == _sample(Format.JSON)


@pytest.mark.parametrize("fmt", STRUCTURED)
async def test_sample_roundtrip_stable(fmt: Format) -> None:
    tree = _sample(fmt)
    revived = loads(dumps(tree, format=fmt), format=fmt)
    expected = _without_null(tree) if fmt is Format.TOML else tree
    assert revived == expected


async def test_sample_ini_is_flat_strings() -> None:
    tree = _sample(Format.INI)
    assert all(
        isinstance(section, dict) and all(isinstance(v, str) for v in section.values()) for section in tree.values()
    )
