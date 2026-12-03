"""Content embedding — the document indexes, companion files carry the content.

`Embedder` walks a decoded tree and inlines every string found under a declared key
(`source` by convention). The string names a file, resolved against the directory of
the document that references it and confined inside the root: a `.md` file is inlined
as text, a structured file (`.json`, `.yaml`, `.toml`, …) is decoded through the
registry's codec and embedded as a tree, recursively. Cycles are refused. The result is
a copy; a failing reference raises before any tree is returned, so partial embedding
never leaks.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from eserde.infra.errors import LoadError
from eserde.logic.format.resolver import FormatResolver
from eserde.models.shared.format import Format

if TYPE_CHECKING:
    from collections.abc import Sequence

    from eserde.logic.codec.registry import CodecRegistry
    from eserde.models.shared.jsonable import Jsonable

MAX_EMBED_BYTES: Final = 16 * 1024 * 1024
DEFAULT_EMBED_KEYS: Final[tuple[str, ...]] = ("source",)
_MARKDOWN: Final = "markdown"


class _Scope(NamedTuple):
    """Where one walk stands: the declared keys, the confinement root, the current base and the open chain."""

    keys: frozenset[str]
    root: Path
    base: Path
    registry: CodecRegistry
    chain: frozenset[Path]


class Embedder:
    """Inlines the files a decoded tree references, up to `limit` bytes per file."""

    __slots__ = ("_limit",)

    def __init__(self, limit: int = MAX_EMBED_BYTES) -> None:
        """Bound the size of every embedded file at `limit` bytes."""
        self._limit = limit

    ##### PRIVATE #####

    def _run_walk(self, node: Jsonable, scope: _Scope) -> Jsonable:
        match node:
            case dict():
                return {
                    key: (
                        self._run_inline(value, node, scope)
                        if key in scope.keys and isinstance(value, str)
                        else self._run_walk(value, scope)
                    )
                    for key, value in node.items()
                }
            case list():
                return [self._run_walk(value, scope) for value in node]
            case _:
                return node

    def _run_inline(self, reference: str, parent: dict[str, Jsonable], scope: _Scope) -> Jsonable:
        path = self._run_confine(Path(reference), scope)
        kind = self._run_kind(path, reference)
        if (declared := parent.get("format")) is not None and declared != kind:
            msg = f"reference {reference!r} is {kind}, but its sibling format declares {declared!r}"
            raise LoadError(msg)
        self._run_check(path, reference, scope)
        match kind:
            case Format() as fmt:
                return self._run_nested(fmt, path, reference, scope)
            case _:
                return self._run_text(path, reference)

    @staticmethod
    def _run_kind(path: Path, reference: str) -> Format | str:
        """`markdown` for `.md`, the detected `Format` for structured files; anything else is refused."""
        match path.suffix.lower(), FormatResolver.detect(path):
            case ".md", _:
                return _MARKDOWN
            case _, Format() as fmt:
                return fmt
            case _:
                msg = f"cannot embed {reference!r}: expected .md or a structured format ({' · '.join(Format)})"
                raise LoadError(msg)

    def _run_check(self, path: Path, reference: str, scope: _Scope) -> None:
        match path:
            case _ if not path.is_file():
                msg = f"embedded file not found: {reference!r} (base {scope.base})"
                raise LoadError(msg)
            case _ if path.stat().st_size > self._limit:
                msg = f"embedded file too large (> {self._limit} bytes): {reference!r}"
                raise LoadError(msg)

    @staticmethod
    def _run_text(path: Path, reference: str) -> str:
        """Markdown reads in text mode: universal newlines, so CRLF files inline as `\\n` everywhere."""
        try:
            return path.read_text("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            msg = f"cannot embed {reference!r}: {exc}"
            raise LoadError(msg) from exc

    def _run_nested(self, fmt: Format, path: Path, reference: str, scope: _Scope) -> Jsonable:
        """Decode through the registry's codec, then embed the sub-tree relative to its own directory."""
        if path in scope.chain:
            msg = f"embedding cycle: {reference!r} is already being embedded"
            raise LoadError(msg)
        try:
            tree = scope.registry.get(fmt).loads(path.read_bytes())
        except (OSError, LoadError) as exc:
            msg = f"cannot embed {reference!r}: {exc}"
            raise LoadError(msg) from exc
        return self._run_walk(tree, scope._replace(base=path.parent, chain=scope.chain | {path}))

    @staticmethod
    def _run_confine(path: Path, scope: _Scope) -> Path:
        resolved = (scope.base / path if not path.is_absolute() else path).resolve()
        if scope.root not in resolved.parents and resolved != scope.root:
            msg = f"embedded path escapes the document root: {path} (root {scope.root})"
            raise LoadError(msg)
        return resolved

    ############################################################

    ##### PUBLIC #####

    def run(self, obj: Jsonable, keys: Sequence[str], root: Path, registry: CodecRegistry) -> Jsonable:
        """Return a copy of `obj` with every reference under `keys` replaced by the file's content."""
        anchor = root.resolve()
        return self._run_walk(obj, _Scope(frozenset(keys), anchor, anchor, registry, frozenset()))
