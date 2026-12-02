"""Codec registry — one active `CodecPort` per `Format`, plus the default wiring.

The registry is the swap point between engines: `loads("x", format=Format.YAML)` is
oblivious to whether YAML resolves to the native Rust codec or a msgspec one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Self

from eserde.backends.msgspec.json import MsgspecJsonCodec
from eserde.backends.native.csv import NativeCsvCodec, NativeTsvCodec
from eserde.backends.native.ini import NativeIniCodec
from eserde.backends.native.jsonc import NativeJsoncCodec
from eserde.backends.native.toml import NativeTomlCodec
from eserde.backends.native.yaml import NativeYamlCodec
from eserde.infra.errors import CodecError

if TYPE_CHECKING:
    from eserde.models.shared.format import Format
    from eserde.ports.providers import CodecPort

_DEFAULT_CODECS: Final[tuple[CodecPort, ...]] = (
    MsgspecJsonCodec(),
    NativeJsoncCodec(),
    NativeYamlCodec(),
    NativeTomlCodec(),
    NativeIniCodec(),
    NativeCsvCodec(),
    NativeTsvCodec(),
)


class CodecRegistry:
    """Mapping of `Format` to active `CodecPort`. Mutable, supports runtime replacement."""

    __slots__ = ("_codecs",)

    def __init__(self, codecs: dict[Format, CodecPort] | None = None) -> None:
        """Seed from a `Format → CodecPort` mapping (default wiring uses it directly); empty otherwise."""
        self._codecs: dict[Format, CodecPort] = dict(codecs or {})

    ##### PUBLIC #####

    @classmethod
    def default(cls) -> Self:
        """Fresh registry wired to the default backends: msgspec (C) for JSON, native Rust for the rest."""
        return cls({codec.format: codec for codec in _DEFAULT_CODECS})

    def register(self, codec: CodecPort, *, format: Format | None = None, override: bool = False) -> None:
        """Bind `codec` to a format. Defaults to `codec.format`; raises if already bound unless `override`."""
        fmt = format or codec.format
        if not override and fmt in self._codecs:
            msg = f"codec for {fmt.value!r} already registered; pass override=True to replace"
            raise CodecError(msg)
        self._codecs[fmt] = codec

    def replace(self, format: Format, codec: CodecPort) -> CodecPort:
        """Swap the codec for `format` and return the previous one. Raises if none was registered."""
        if (previous := self._codecs.get(format)) is None:
            msg = f"no codec registered for {format.value!r}"
            raise CodecError(msg)
        self._codecs[format] = codec
        return previous

    def get(self, format: Format) -> CodecPort:
        """Retrieve the active codec for `format`. Raises if unregistered."""
        if (codec := self._codecs.get(format)) is None:
            msg = f"no codec registered for {format.value!r}"
            raise CodecError(msg)
        return codec

    def has(self, format: Format) -> bool:
        """Whether `format` has an active codec."""
        return format in self._codecs

    def formats(self) -> frozenset[Format]:
        """Snapshot of formats with active codecs."""
        return frozenset(self._codecs)


default_registry = CodecRegistry.default()
