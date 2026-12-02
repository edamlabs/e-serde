"""CSV/TSV codecs — `csv` crate (BurntSushi, RFC 4180) via the native extension.

Documents decode to `list[dict]`: the header names the columns and every column is
type-inferred across its values exactly like polars (empty fields are `null`,
integers past i64 stay exact, bools demote mixed columns to strings). Encoding
requires a non-empty list of uniform mappings; the first record's keys are the header.

Streaming (`iloads`/`idumps`) iterates one record at a time; without the whole file
the inference is per cell, so mixed-kind columns may vary row to row.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, ClassVar

from eserde import _native
from eserde.backends.base import NativeCodec
from eserde.backends.ports import NativeCsvModulePort
from eserde.infra.errors import DumpError, LoadError
from eserde.models.shared.format import Format

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from eserde.backends.ports import NativeStreamPort
    from eserde.models.shared.jsonable import Jsonable, JsonLike


class _NativeCsvStreaming(NativeCodec[NativeCsvModulePort]):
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


class NativeCsvCodec(_NativeCsvStreaming):
    """RFC 4180 loader/dumper backed by the `csv` Rust crate, comma-delimited."""

    format: ClassVar[Format] = Format.CSV
    backend = _native.csv


class NativeTsvCodec(_NativeCsvStreaming):
    """RFC 4180 loader/dumper backed by the `csv` Rust crate, tab-delimited."""

    format: ClassVar[Format] = Format.TSV
    backend = _native.tsv
