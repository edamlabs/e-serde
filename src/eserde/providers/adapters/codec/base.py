"""Shared bases for codecs over the native Rust extension.

`eserde._native` functions take `str` and dump to `str`; this base adapts them to the
bytes-in/bytes-out `CodecPort` contract and maps backend exceptions onto the e-serde hierarchy.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, ClassVar

from eserde.infra.errors import DumpError, LoadError
from eserde.ports.providers.codec import CodecPort, NativeCsvModulePort, NativeModulePort, StreamingCodecPort

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from eserde.models.shared.format import Format
    from eserde.models.shared.jsonable import Jsonable, JsonLike
    from eserde.ports.providers.codec import NativeStreamPort


class NativeCodecAdapter[M: NativeModulePort](CodecPort):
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


class CsvStreamingAdapter(NativeCodecAdapter[NativeCsvModulePort], StreamingCodecPort):
    """Shared streaming surface: record-at-a-time iteration over the `csv` crate."""

    ##### PRIVATE #####

    def _common_create(self, open_stream: Callable[[], NativeStreamPort]) -> NativeStreamPort:
        try:
            return open_stream()
        except ValueError as exc:
            msg = f"{self.format.value} decode failed: {exc}"
            raise LoadError(msg) from exc

    def _common_guard(self, rows: NativeStreamPort) -> Iterator[Jsonable]:
        try:
            yield from rows
        except ValueError as exc:
            msg = f"{self.format.value} decode failed: {exc}"
            raise LoadError(msg) from exc

    def _iterdumps_header(self, first: JsonLike) -> list[str]:
        match first:
            case Mapping():
                return list(first)
            case _:
                msg = f"{self.format.value} dumps expects records that are mappings, got {type(first).__name__}"
                raise DumpError(msg)

    ############################################################

    ##### PUBLIC #####

    def iterloads(self, data: bytes) -> Iterator[Jsonable]:
        """Yield one decoded row at a time from an in-memory document."""
        return self._common_guard(self._common_create(lambda: self.backend.stream(data)))

    def iterload_path(self, path: Path) -> Iterator[Jsonable]:
        """Yield one decoded row at a time straight from a file."""
        return self._common_guard(self._common_create(lambda: self.backend.stream_at(str(path))))

    def iterdumps(self, obj: Iterable[JsonLike]) -> Iterator[bytes]:
        """Yield the header, then one encoded line per record; the first record names the columns."""
        rows = iter(obj)
        first = next(rows)
        header = self._iterdumps_header(first)
        yield self.backend.dumps_header(header).encode()
        yield self.backend.dumps_row(header, 0, first).encode()
        yield from (self.backend.dumps_row(header, number, row).encode() for number, row in enumerate(rows, 1))
