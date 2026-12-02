"""What a codec asks of the native extension submodule it binds."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterator

    from eserde.models.shared.jsonable import Jsonable, JsonLike


class NativeModulePort(Protocol):
    """A format submodule of `eserde._native`: `str` in, tree out, tree in, `str` out."""

    def loads(self, data: str) -> Jsonable:
        """Decode a UTF-8 document into a primitive tree."""
        ...

    def dumps(self, obj: JsonLike) -> str:
        """Encode a primitive tree into a document."""
        ...


class NativeStreamPort(Protocol):
    """A record cursor over a delimited document."""

    def __iter__(self) -> Iterator[Jsonable]:
        """The cursor itself."""
        ...

    def __next__(self) -> Jsonable:
        """The next record; raises `StopIteration` at the end."""
        ...


class NativeCsvModulePort(NativeModulePort, Protocol):
    """The CSV and TSV submodules: whole documents plus record-at-a-time streaming."""

    ##### PUBLIC #####

    def stream(self, data: bytes) -> NativeStreamPort:
        """Cursor over an in-memory document."""
        ...

    def stream_at(self, path: str) -> NativeStreamPort:
        """Cursor over a file, read as it is consumed."""
        ...

    def dumps_header(self, header: list[str]) -> str:
        """The header line."""
        ...

    def dumps_row(self, header: list[str], number: int, row: JsonLike) -> str:
        """One data line, `number` being its zero-based position."""
        ...
