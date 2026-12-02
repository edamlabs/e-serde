"""JSONC codec — `jsonc-parser` (Deno) via the native extension.

Accepts comments, trailing commas, unquoted object keys and single-quoted strings.
`dumps` emits strict JSON: comments are not preserved on round-trip.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from eserde import _native
from eserde.backends.base import NativeCodec
from eserde.backends.ports import NativeModulePort
from eserde.models.shared.format import Format

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from eserde.models.shared.jsonable import Jsonable, JsonLike


class NativeJsoncCodec(NativeCodec[NativeModulePort]):
    """JSONC loader backed by the Deno `jsonc-parser` Rust crate."""

    format: ClassVar[Format] = Format.JSONC
    backend = _native.jsonc

    ##### PUBLIC #####

    def iterloads(self, data: bytes) -> Iterator[Jsonable]:
        """Yield one decoded document per non-blank line."""
        return (self.loads(line) for line in data.splitlines() if line.strip())

    def iterload_path(self, path: Path) -> Iterator[Jsonable]:
        """Yield one decoded document per non-blank line of a file, read as it is consumed."""
        with path.open("rb") as handle:
            yield from (self.loads(line) for line in handle if line.strip())

    def iterdumps(self, obj: Iterable[JsonLike]) -> Iterator[bytes]:
        """Yield one strict-JSON line per record."""
        yield from (self.dumps(record) + b"\n" for record in obj)
