"""The composition root: the one module that names a codec adapter, binding each to its format."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from eserde.providers.adapters.codec.csv import CsvCodecAdapter
from eserde.providers.adapters.codec.ini import IniCodecAdapter
from eserde.providers.adapters.codec.jsonc import JsoncCodecAdapter
from eserde.providers.adapters.codec.msgspec import MsgspecCodecAdapter
from eserde.providers.adapters.codec.toml import TomlCodecAdapter
from eserde.providers.adapters.codec.tsv import TsvCodecAdapter
from eserde.providers.adapters.codec.yaml import YamlCodecAdapter

if TYPE_CHECKING:
    from eserde.logic.codec.registry import CodecRegistry
    from eserde.ports.providers.codec import CodecPort

_BUILTIN: Final[tuple[CodecPort, ...]] = (
    MsgspecCodecAdapter(),
    JsoncCodecAdapter(),
    YamlCodecAdapter(),
    TomlCodecAdapter(),
    IniCodecAdapter(),
    CsvCodecAdapter(),
    TsvCodecAdapter(),
)


class CodecDeps:
    """Wires the built-in codecs: msgspec (C) for JSON, native Rust for the rest."""

    ##### PUBLIC #####

    @staticmethod
    def wire(registry: CodecRegistry) -> CodecRegistry:
        """`registry` with every built-in codec bound to its format; returned for chaining."""
        [registry.register(codec, override=True) for codec in _BUILTIN]
        return registry
