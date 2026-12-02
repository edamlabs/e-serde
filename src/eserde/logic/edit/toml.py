"""A TOML document edited in place: comments, key order and whitespace survive every change.

Backed by the `toml_edit` crate through `eserde._native.tomledit`. Reads return what `loads` returns
(`Jsonable`; datetimes as ISO strings); a write leaves every byte it does not touch exactly as it was.
"""

from __future__ import annotations

from collections.abc import Iterator, MutableMapping
from pathlib import Path as FilePath
from typing import TYPE_CHECKING, Self

from eserde import _native
from eserde.infra.errors import DumpError, LoadError
from eserde.logic.encode.encoder import encode

if TYPE_CHECKING:
    from eserde._native import _TomlDocument
    from eserde.models.shared.jsonable import Jsonable

type Part = str | int
type Path = str | tuple[Part, ...]


class TomlEdit(MutableMapping[str, "Jsonable | TomlEdit"]):
    """A format-preserving TOML table, the whole document or a view into it.

    A key is a name, a dotted path (`"server.tls.cert"`) or a tuple whose items are names or array
    indexes (`("worker", 0, "name")`; use a tuple for a key that contains a dot). Reading a table gives
    a live `TomlEdit` view; any other value comes back as plain `Jsonable`.
    """

    __slots__ = ("_doc", "_path")

    def __init__(self, doc: _TomlDocument, path: tuple[Part, ...] = ()) -> None:
        """Bind a view to a native document and the path it stands at."""
        self._doc = doc
        self._path = path

    ##### PRIVATE #####

    @staticmethod
    def _common_parts(key: Path) -> tuple[Part, ...]:
        parts = tuple(key.split(".")) if isinstance(key, str) else key
        if not parts or not all(isinstance(p, str | int) and not isinstance(p, bool) for p in parts):
            msg = f"a TOML path is a dotted name or a tuple of names and indexes, got {key!r}"
            raise TypeError(msg)
        return parts

    def _common_path(self, key: Path) -> tuple[Part, ...]:
        return (*self._path, *self._common_parts(key))

    ############################################################

    ##### PUBLIC #####

    @classmethod
    def read(cls, source: bytes | str | FilePath) -> Self:
        """Open TOML text, UTF-8 bytes or a file; invalid input raises `LoadError`."""
        match source:
            case FilePath():
                text = source.read_text(encoding="utf-8")
            case bytes():
                try:
                    text = source.decode("utf-8")
                except UnicodeDecodeError as exc:
                    msg = f"toml decode failed: {exc}"
                    raise LoadError(msg) from exc
            case _:
                text = source
        return cls.parse(text)

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse `text`; invalid TOML raises `LoadError`."""
        try:
            return cls(_native.tomledit.Document(text))
        except ValueError as exc:
            msg = f"toml decode failed: {exc}"
            raise LoadError(msg) from exc

    def __getitem__(self, key: Path) -> Jsonable | TomlEdit:
        """A table as a live view, anything else as a plain value; `KeyError` when absent."""
        path = self._common_path(key)
        return type(self)(self._doc, path) if self._doc.is_table(path) else self._doc.get(path)

    def __setitem__(self, key: Path, value: Jsonable | TomlEdit) -> None:
        """Set a value, creating missing tables on the way; a value TOML cannot hold raises `DumpError`."""
        try:
            self._doc.set(self._common_path(key), encode(value))
        except (TypeError, ValueError) as exc:
            msg = f"toml encode failed: {exc}"
            raise DumpError(msg) from exc

    def __delitem__(self, key: Path) -> None:
        """Remove a key (its leading comment goes with it) or an array item; `KeyError` when absent."""
        self._doc.delete(self._common_path(key))

    def __iter__(self) -> Iterator[str]:
        """The table's keys in document order."""
        return iter(self._doc.keys(self._path))

    def __len__(self) -> int:
        """The number of keys in the table."""
        return len(self._doc.keys(self._path))

    def render(self) -> str:
        """The whole document as text: untouched regions byte-identical, every comment kept."""
        return self._doc.render()

    def __str__(self) -> str:
        """The rendered document."""
        return self.render()
