"""MsgspecCodecAdapter coverage — msgspec.json C decoder."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING

import pytest

from eserde.infra.errors import DumpError, LoadError
from eserde.models.shared.format import Format
from eserde.models.shared.jsonable import JsonLike
from eserde.providers.adapters.codec.msgspec import MsgspecCodecAdapter

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable


@pytest.fixture
def codec() -> MsgspecCodecAdapter:
    return MsgspecCodecAdapter()


async def test_codec_format_is_json() -> None:
    assert MsgspecCodecAdapter.format is Format.JSON


async def test_roundtrip_small(codec: MsgspecCodecAdapter, small_payload: dict[str, Jsonable]) -> None:
    assert codec.loads(codec.dumps(small_payload)) == small_payload


async def test_roundtrip_nested(codec: MsgspecCodecAdapter, nested_payload: dict[str, Jsonable]) -> None:
    assert codec.loads(codec.dumps(nested_payload)) == nested_payload


async def test_loads_preserves_key_order(codec: MsgspecCodecAdapter) -> None:
    loaded = codec.loads(b'{"z": 1, "a": 2, "m": 3}')
    assert isinstance(loaded, dict)
    assert list(loaded) == ["z", "a", "m"]


async def test_loads_invalid_raises(codec: MsgspecCodecAdapter) -> None:
    with pytest.raises(LoadError):
        codec.loads(b"{not json}")


async def test_loads_non_utf8_raises(codec: MsgspecCodecAdapter) -> None:
    with pytest.raises(LoadError):
        codec.loads(b"\xff\xfe")


async def test_dumps_unsupported_type_raises(codec: MsgspecCodecAdapter) -> None:
    class _Unserializable(Mapping[str, JsonLike]):
        def __getitem__(self, key: str) -> JsonLike:
            raise KeyError(key)

        def __iter__(self) -> Iterator[str]:
            return iter(())

        def __len__(self) -> int:
            return 0

    with pytest.raises(DumpError):
        codec.dumps({"x": _Unserializable()})
