"""CodecRegistry behavior: register, get, replace, has, formats + default wiring."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import pytest

from eserde.deps import CodecDeps
from eserde.infra.errors import CodecError
from eserde.logic.codec.registry import CodecRegistry, default_registry
from eserde.models.shared.format import Format
from eserde.ports.providers.codec import CodecPort
from eserde.providers.adapters.codec.msgspec import MsgspecCodecAdapter
from eserde.providers.adapters.codec.toml import TomlCodecAdapter

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable, JsonLike


class _StubJsonCodec:
    format: ClassVar[Format] = Format.JSON

    def loads(self, data: bytes) -> Jsonable:
        return {"stub": True}

    def dumps(self, obj: JsonLike) -> bytes:
        return b'{"stub":true}'


async def test_default_registry_covers_all_formats() -> None:
    assert default_registry.formats() == frozenset(Format)


async def test_default_backends_are_msgspec_json_and_native_rest() -> None:
    registry = CodecDeps.wire(CodecRegistry())
    assert isinstance(registry.get(Format.JSON), MsgspecCodecAdapter)
    assert isinstance(registry.get(Format.TOML), TomlCodecAdapter)


async def test_register_then_get() -> None:
    registry = CodecRegistry()
    codec = MsgspecCodecAdapter()
    registry.register(codec)
    assert registry.get(Format.JSON) is codec


async def test_register_duplicate_raises() -> None:
    registry = CodecRegistry()
    registry.register(MsgspecCodecAdapter())
    with pytest.raises(CodecError, match="already registered"):
        registry.register(MsgspecCodecAdapter())


async def test_register_override_replaces() -> None:
    registry = CodecRegistry()
    registry.register(MsgspecCodecAdapter())
    new_codec = _StubJsonCodec()
    registry.register(new_codec, override=True)
    assert registry.get(Format.JSON) is new_codec


async def test_replace_returns_previous() -> None:
    registry = CodecRegistry()
    original = MsgspecCodecAdapter()
    registry.register(original)
    new_codec = _StubJsonCodec()
    previous = registry.replace(Format.JSON, new_codec)
    assert previous is original
    assert registry.get(Format.JSON) is new_codec


async def test_replace_missing_raises() -> None:
    registry = CodecRegistry()
    with pytest.raises(CodecError, match="no codec registered"):
        registry.replace(Format.JSON, _StubJsonCodec())


async def test_get_missing_raises() -> None:
    registry = CodecRegistry()
    with pytest.raises(CodecError, match="no codec registered"):
        registry.get(Format.YAML)


async def test_has_reflects_registration() -> None:
    registry = CodecRegistry()
    assert not registry.has(Format.JSON)
    registry.register(MsgspecCodecAdapter())
    assert registry.has(Format.JSON)


async def test_stub_codec_is_runtime_checkable() -> None:
    assert isinstance(_StubJsonCodec(), CodecPort)


async def test_register_explicit_format_overrides_codec_format() -> None:
    registry = CodecRegistry()
    registry.register(TomlCodecAdapter(), format=Format.INI)
    assert registry.get(Format.INI).format is Format.TOML
