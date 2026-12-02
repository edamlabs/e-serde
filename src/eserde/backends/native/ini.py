"""INI codec — `rust-ini` via the native extension.

Deliberately stricter than `configparser`: no interpolation, no DEFAULT inheritance,
keys outside a section are rejected. Multi-line values round-trip through
`\n`/`\\` escapes (rust-ini dialect). Values always decode to `str`;
type them with `msgspec` + `type=`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from eserde import _native
from eserde.backends.base import NativeCodec
from eserde.backends.ports import NativeModulePort
from eserde.infra.errors import DumpError
from eserde.models.shared.format import Format

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import JsonLike


class NativeIniCodec(NativeCodec[NativeModulePort]):
    """INI loader/dumper backed by the `rust-ini` crate."""

    format: ClassVar[Format] = Format.INI
    backend = _native.ini

    def dumps(self, obj: JsonLike) -> bytes:
        """Encode a mapping of sections; anything else is rejected."""
        if not isinstance(obj, dict):
            msg = f"INI dumps expects a mapping of sections, got {type(obj).__name__}"
            raise DumpError(msg)
        return super().dumps(obj)
