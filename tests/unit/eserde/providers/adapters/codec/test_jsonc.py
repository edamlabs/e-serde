"""JsoncCodecAdapter coverage — jsonc-parser (Deno)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from eserde.infra.errors import LoadError
from eserde.models.shared.format import Format
from eserde.providers.adapters.codec.jsonc import JsoncCodecAdapter

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable


@pytest.fixture
def codec() -> JsoncCodecAdapter:
    return JsoncCodecAdapter()


async def test_codec_format_is_jsonc() -> None:
    assert JsoncCodecAdapter.format is Format.JSONC


async def test_loads_line_and_block_comments(codec: JsoncCodecAdapter) -> None:
    data = b'{\n  // line\n  "a": 1 /* block */, "b": 2\n}\n'
    assert codec.loads(data) == {"a": 1, "b": 2}


async def test_loads_trailing_comma_and_loose_keys(codec: JsoncCodecAdapter) -> None:
    assert codec.loads(b"{a: 1, b: [2, 3,],}") == {"a": 1, "b": [2, 3]}


async def test_loads_single_quoted_strings(codec: JsoncCodecAdapter) -> None:
    assert codec.loads(b"{'k': 'v'}") == {"k": "v"}


async def test_dumps_emits_strict_json(codec: JsoncCodecAdapter, small_payload: dict[str, Jsonable]) -> None:
    assert codec.loads(codec.dumps(small_payload)) == small_payload


async def test_loads_invalid_raises(codec: JsoncCodecAdapter) -> None:
    with pytest.raises(LoadError):
        codec.loads(b'{"a": ')
