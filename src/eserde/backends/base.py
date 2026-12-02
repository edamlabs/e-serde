"""Shared base for codecs over the native Rust extension.

`eserde._native` functions take `str` and dump to `str`; this base adapts them to the
bytes-in/bytes-out `CodecPort` contract and maps backend exceptions onto the e-serde hierarchy.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from eserde.backends.ports import NativeModulePort
from eserde.infra.errors import DumpError, LoadError

if TYPE_CHECKING:
    from eserde.models.shared.format import Format
    from eserde.models.shared.jsonable import Jsonable, JsonLike


class NativeCodec[M: NativeModulePort]:
    """Codec bound to one submodule of the native extension (`_native.yaml`, `_native.toml`, ...)."""

    format: ClassVar[Format]
    backend: M

    def loads(self, data: bytes) -> Jsonable:
        """Decode a UTF-8 document, mapping backend failures onto `LoadError`."""
        try:
            return self.backend.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            msg = f"{self.format.value} decode failed: {exc}"
            raise LoadError(msg) from exc

    def dumps(self, obj: JsonLike) -> bytes:
        """Encode a primitive tree, mapping backend failures onto `DumpError`."""
        try:
            return self.backend.dumps(obj).encode("utf-8")
        except (TypeError, ValueError) as exc:
            msg = f"{self.format.value} encode failed: {exc}"
            raise DumpError(msg) from exc
