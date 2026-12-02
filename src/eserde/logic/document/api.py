"""Public facade — the whole library is twelve functions with json-module semantics.

`loads`/`dumps` operate on `bytes | str | Path`; `load`/`dump` operate on files
(`Path` or open binary handles); `*`-prefixed async twins offload both I/O and GIL-free
native decoding to worker threads. Passing `type=` decodes the plain tree through
`msgspec.convert` into any Struct/dataclass/TypedDict — frozen models are the point.
"""

from __future__ import annotations

from asyncio import to_thread
from typing import TYPE_CHECKING, Final, overload

from eserde.logic.codec.registry import CodecRegistry, default_registry
from eserde.logic.document.dumper import DocumentDumper
from eserde.logic.document.loader import DocumentLoader
from eserde.logic.document.streamer import DocumentStreamer
from eserde.logic.edit.toml import TomlEdit
from eserde.logic.format.resolver import FormatResolver
from eserde.models.shared.format import Format

if TYPE_CHECKING:
    import builtins
    from collections.abc import AsyncIterable, AsyncIterator, Iterable, Iterator
    from pathlib import Path

    from eserde.logic.document.models import (
        DecHook,
        Embed,
        FormatLike,
        Interpolate,
        ObjectHook,
        Source,
        Target,
    )
    from eserde.logic.encode.encoder import Default, Encoders
    from eserde.models.shared.jsonable import Jsonable, JsonLike

_LOADER: Final = DocumentLoader()
_DUMPER: Final = DocumentDumper()
_STREAMER: Final = DocumentStreamer()


def iloads(
    source: Source,
    *,
    format: FormatLike | None = None,
    registry: CodecRegistry = default_registry,
) -> Iterator[Jsonable]:
    """Iterate records from a streamed document: CSV/TSV rows, NDJSON lines.

    One record materialized at a time; `Path` sources are opened by the reader,
    never read whole. Type claims follow the streaming contract of each format
    (CSV types cells per-value, not per-column; see `docs/formats`).
    """
    return _STREAMER.plan(source, format, registry).records()


def idumps(
    obj: Iterable[JsonLike],
    *,
    format: FormatLike = Format.JSON,
    registry: CodecRegistry = default_registry,
) -> Iterator[bytes]:
    """Iterate encoded chunks, one record at a time; concatenating them is the document."""
    return _STREAMER.codec(FormatResolver.coerce(format), registry).iterdumps(obj)


def ailoads(
    source: Source,
    *,
    format: FormatLike | None = None,
    registry: CodecRegistry = default_registry,
) -> AsyncIterator[Jsonable]:
    """Async variant of `iloads`: batches drained off the event loop, eager validation."""
    return _STREAMER.reads(_STREAMER.plan(source, format, registry))


def aidumps(
    obj: Iterable[JsonLike] | AsyncIterable[JsonLike],
    *,
    format: FormatLike = Format.JSON,
    registry: CodecRegistry = default_registry,
) -> AsyncIterator[bytes]:
    """Async variant of `idumps`; `obj` may be a sync or async iterable."""
    return _STREAMER.writes(_STREAMER.codec(FormatResolver.coerce(format), registry), obj)


@overload
def loads[T](
    source: Source,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T],
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T: ...


@overload
def loads(
    source: Source,
    *,
    format: FormatLike | None = None,
    type: None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> Jsonable: ...


def loads[T](
    source: Source,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T] | None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T | Jsonable:
    """Decode `source` into native Python objects, or into `type` when a schema is given.

    `format` accepts a `Format` member or its plain name; `Path` sources infer it from
    the extension, and JSON-object-shaped `bytes`/`str` may sniff it — anything else
    must declare it. `object_hook` post-processes every decoded mapping (json
    semantics); `dec_hook` teaches `type=` about custom fields (msgspec semantics).
    `embed` inlines references: `True` resolves `source:` keys against the document's
    directory (or `root=`), a sequence names the keys to treat as references — `.md`
    files inline as text, structured files decode through `registry` and embed as trees.
    `interpolate` expands compose-style `${VAR:-default}` in string values before
    embedding: `True` reads the process environment, a mapping supplies the variables.
    """
    return _LOADER.loads(
        source,
        format=format,
        type=type,
        strict=strict,
        registry=registry,
        object_hook=object_hook,
        dec_hook=dec_hook,
        embed=embed,
        root=root,
        interpolate=interpolate,
    )


@overload
def load[T](
    target: Target,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T],
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T: ...


@overload
def load(
    target: Target,
    *,
    format: FormatLike | None = None,
    type: None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> Jsonable: ...


def load[T](
    target: Target,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T] | None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T | Jsonable:
    """Decode a file (path as `str` or `Path`, or an open binary handle)."""
    return _LOADER.load(
        target,
        format=format,
        type=type,
        strict=strict,
        registry=registry,
        object_hook=object_hook,
        dec_hook=dec_hook,
        embed=embed,
        root=root,
        interpolate=interpolate,
    )


@overload
async def aloads[T](
    source: Source,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T],
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T: ...


@overload
async def aloads(
    source: Source,
    *,
    format: FormatLike | None = None,
    type: None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> Jsonable: ...


async def aloads[T](
    source: Source,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T] | None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T | Jsonable:
    """Async variant of `loads`: the whole sync pipeline runs off the event loop."""
    return await to_thread(
        _LOADER.loads,
        source,
        format=format,
        type=type,
        strict=strict,
        registry=registry,
        object_hook=object_hook,
        dec_hook=dec_hook,
        embed=embed,
        root=root,
        interpolate=interpolate,
    )


@overload
async def aload[T](
    target: Target,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T],
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T: ...


@overload
async def aload(
    target: Target,
    *,
    format: FormatLike | None = None,
    type: None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> Jsonable: ...


async def aload[T](
    target: Target,
    *,
    format: FormatLike | None = None,
    type: builtins.type[T] | None = None,
    strict: bool = True,
    registry: CodecRegistry = default_registry,
    object_hook: ObjectHook | None = None,
    dec_hook: DecHook | None = None,
    embed: Embed = False,
    root: str | Path | None = None,
    interpolate: Interpolate = False,
) -> T | Jsonable:
    """Async variant of `load`: the whole sync pipeline runs off the event loop."""
    return await to_thread(
        _LOADER.load,
        target,
        format=format,
        type=type,
        strict=strict,
        registry=registry,
        object_hook=object_hook,
        dec_hook=dec_hook,
        embed=embed,
        root=root,
        interpolate=interpolate,
    )


def dumps[T](
    obj: T,
    *,
    format: FormatLike = Format.JSON,
    registry: CodecRegistry = default_registry,
    default: Default | None = None,
    encoders: Encoders | None = None,
) -> bytes:
    """Encode `obj` to bytes in `format`, normalizing through the Jsonable encoder first.

    `encoders`/`default` customize the normalization per call, json/orjson semantics.
    """
    return _DUMPER.dumps(obj, format=format, registry=registry, default=default, encoders=encoders)


def dump[T](
    obj: T,
    target: Target,
    *,
    format: FormatLike | None = None,
    registry: CodecRegistry = default_registry,
    default: Default | None = None,
    encoders: Encoders | None = None,
) -> None:
    """Encode `obj` straight into a file. Format inferred from the path; handles require it."""
    _DUMPER.dump(obj, target, format=format, registry=registry, default=default, encoders=encoders)


async def adumps[T](
    obj: T,
    *,
    format: FormatLike = Format.JSON,
    registry: CodecRegistry = default_registry,
    default: Default | None = None,
    encoders: Encoders | None = None,
) -> bytes:
    """Async variant of `dumps`."""
    return await to_thread(dumps, obj, format=format, registry=registry, default=default, encoders=encoders)


async def adump[T](
    obj: T,
    target: Target,
    *,
    format: FormatLike | None = None,
    registry: CodecRegistry = default_registry,
    default: Default | None = None,
    encoders: Encoders | None = None,
) -> None:
    """Async variant of `dump`: the whole sync pipeline runs off the event loop."""
    await to_thread(dump, obj, target, format=format, registry=registry, default=default, encoders=encoders)


def edit_toml(source: bytes | str | Path) -> TomlEdit:
    """Open TOML text, bytes or a file as a document edited in place: comments, order and formatting survive `render`."""
    return TomlEdit.read(source)
