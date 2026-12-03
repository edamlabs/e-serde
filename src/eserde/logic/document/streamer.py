"""Record streaming — one record at a time, sync or off the event loop."""

from __future__ import annotations

from asyncio import to_thread
from collections.abc import AsyncIterable
from itertools import islice
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from eserde.infra.errors import FormatError
from eserde.logic.format.resolver import FormatResolver
from eserde.ports.providers.codec import StreamingCodecPort

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable, Iterator

    from eserde.logic.codec.registry import CodecRegistry
    from eserde.logic.document.models import FormatLike, Source
    from eserde.models.shared.format import Format
    from eserde.models.shared.jsonable import Jsonable, JsonLike

_STREAM_BATCH: Final = 1024


class StreamPlan(NamedTuple):
    """A source resolved against a streaming codec: the bytes or the path to read records from."""

    codec: StreamingCodecPort
    data: bytes | None
    path: Path | None

    def records(self) -> Iterator[Jsonable]:
        """The plan's records, one at a time; a plan with neither data nor path is refused."""
        match self.path, self.data:
            case Path() as path, _:
                return self.codec.iterload_path(path)
            case _, bytes() as data:
                return self.codec.iterloads(data)
            case _:
                msg = "stream plan carries neither data nor path"
                raise FormatError(msg)


class DocumentStreamer:
    """Plans and drains record streams over the streaming codecs of a registry."""

    __slots__ = ()

    ##### PRIVATE #####

    @staticmethod
    def _common_batch[T](iterator: Iterator[T]) -> list[T]:
        return list(islice(iterator, _STREAM_BATCH))

    @staticmethod
    def _writes_batch(codec: StreamingCodecPort, records: list[JsonLike]) -> list[bytes]:
        return list(codec.iterdumps(records))

    ############################################################

    ##### PUBLIC #####

    def codec(self, fmt: Format, registry: CodecRegistry) -> StreamingCodecPort:
        """The registry's codec for `fmt`, which must stream."""
        match registry.get(fmt):
            case StreamingCodecPort() as codec:
                return codec
            case _:
                streamable = " · ".join(
                    sorted(f.value for f in registry.formats() if isinstance(registry.get(f), StreamingCodecPort))
                )
                msg = f"{fmt.value} does not support streaming — streamable: {streamable}"
                raise FormatError(msg)

    def plan(self, source: Source, format: FormatLike | None, registry: CodecRegistry) -> StreamPlan:
        """`source` resolved to a streaming codec and the bytes or path to read."""
        match source:
            case Path():
                return StreamPlan(self.codec(FormatResolver.from_path(source, format), registry), None, source)
            case bytes():
                return StreamPlan(self.codec(FormatResolver.from_content(format, source), registry), source, None)
            case str():
                data = source.encode("utf-8")
                return StreamPlan(self.codec(FormatResolver.from_content(format, data), registry), data, None)
            case _:
                msg = f"unsupported source type {type(source).__name__!r}"
                raise FormatError(msg)

    async def reads(self, plan: StreamPlan) -> AsyncIterator[Jsonable]:
        """The plan's records, each batch decoded off the event loop."""
        iterator = plan.records()
        while batch := await to_thread(self._common_batch, iterator):
            for record in batch:
                yield record

    async def writes(
        self, codec: StreamingCodecPort, obj: Iterable[JsonLike] | AsyncIterable[JsonLike]
    ) -> AsyncIterator[bytes]:
        """The encoded chunks of `obj` — a sync or async iterable — each batch encoded off the event loop."""
        match obj:
            case AsyncIterable():
                async for record in obj:
                    for chunk in await to_thread(self._writes_batch, codec, [record]):
                        yield chunk
            case _:
                iterator = codec.iterdumps(obj)
                while batch := await to_thread(self._common_batch, iterator):
                    for chunk in batch:
                        yield chunk
