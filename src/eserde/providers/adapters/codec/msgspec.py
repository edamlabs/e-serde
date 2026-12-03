"""JSON codec — `msgspec.json` (C). Fastest-in-class decode, no external deps.

The facade routes `type=` validation through `msgspec.convert` regardless of format;
for JSON that means the plain tree here is the input to the same validated pipeline.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import msgspec

from eserde.infra.errors import DumpError, LoadError
from eserde.models.shared.format import Format
from eserde.ports.providers.codec import CodecPort, StreamingCodecPort

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from eserde.models.shared.jsonable import Jsonable, JsonLike


class MsgspecCodecAdapter(CodecPort, StreamingCodecPort):
    """JSON loader/dumper backed by msgspec's C decoder."""

    format: ClassVar[Format] = Format.JSON

    ##### PRIVATE #####

    def _common_lines(self, lines: Iterable[bytes]) -> Iterator[Jsonable]:
        return (self.loads(line) for line in lines if line.strip())

    ############################################################

    ##### PUBLIC #####

    def loads(self, data: bytes) -> Jsonable:
        """Decode a JSON document with msgspec."""
        try:
            return msgspec.json.decode(data)
        except (UnicodeDecodeError, ValueError) as exc:
            msg = f"json decode failed: {exc}"
            raise LoadError(msg) from exc

    def dumps(self, obj: JsonLike) -> bytes:
        """Encode a primitive tree with msgspec."""
        try:
            return msgspec.json.encode(obj)
        except (TypeError, msgspec.EncodeError, UnicodeEncodeError) as exc:
            msg = f"json encode failed: {exc}"
            raise DumpError(msg) from exc

    def iterloads(self, data: bytes) -> Iterator[Jsonable]:
        """Yield one decoded document per non-blank line."""
        return self._common_lines(data.splitlines())

    def iterload_path(self, path: Path) -> Iterator[Jsonable]:
        """Yield one decoded document per non-blank line of a file, read as it is consumed."""
        with path.open("rb") as handle:
            yield from self._common_lines(handle)

    def iterdumps(self, obj: Iterable[JsonLike]) -> Iterator[bytes]:
        """Yield one JSON line per record."""
        yield from (self.dumps(record) + b"\n" for record in obj)
