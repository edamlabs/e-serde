"""TomlCodecAdapter coverage — toml crate (rust-toml org)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from eserde.infra.errors import DumpError, LoadError
from eserde.models.shared.format import Format
from eserde.providers.adapters.codec.toml import TomlCodecAdapter

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable


@pytest.fixture
def codec() -> TomlCodecAdapter:
    return TomlCodecAdapter()


async def test_codec_format_is_toml() -> None:
    assert TomlCodecAdapter.format is Format.TOML


async def test_roundtrip_nested(codec: TomlCodecAdapter, nested_payload: dict[str, Jsonable]) -> None:
    assert codec.loads(codec.dumps(nested_payload)) == nested_payload


async def test_loads_preserves_document_order(codec: TomlCodecAdapter) -> None:
    data = b"z = 1\n[bravo]\nx = 1\n[alpha]\ny = 2\n"
    loaded = codec.loads(data)
    assert isinstance(loaded, dict)
    assert list(loaded) == ["z", "bravo", "alpha"]


async def test_loads_datetime_as_iso_string(codec: TomlCodecAdapter) -> None:
    loaded = codec.loads(b"dob = 1979-05-27T07:32:00Z\n")
    assert loaded == {"dob": "1979-05-27T07:32:00Z"}


async def test_dumps_preserves_insertion_order(codec: TomlCodecAdapter) -> None:
    out = codec.dumps({"name": "demian", "n": 42}).decode()
    assert out.index("name") < out.index("n =")


async def test_dumps_rejects_null(codec: TomlCodecAdapter) -> None:
    with pytest.raises(DumpError, match="null"):
        codec.dumps({"a": None})


async def test_loads_invalid_raises(codec: TomlCodecAdapter) -> None:
    with pytest.raises(LoadError):
        codec.loads(b"= invalid toml")
