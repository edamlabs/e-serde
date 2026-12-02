"""Document decoding — resolve the source, decode, interpolate, embed, then validate against a schema."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, get_args

import msgspec

from eserde.infra.errors import FormatError, LoadError
from eserde.logic.embed.embedder import DEFAULT_EMBED_KEYS, Embedder
from eserde.logic.format.resolver import FormatResolver
from eserde.logic.interpolate.interpolator import Interpolator

if TYPE_CHECKING:
    import builtins

    from pydantic import TypeAdapter

    from eserde.logic.codec.registry import CodecRegistry
    from eserde.logic.document.models import DecHook, Embed, FormatLike, Interpolate, ObjectHook, Source, Target
    from eserde.models.shared.format import Format
    from eserde.models.shared.jsonable import Jsonable


class DocumentLoader:
    """Decodes documents and files into trees, or into a typed schema when one is given.

    The embedding limit rides on the injected `Embedder`, never on a module constant.
    """

    __slots__ = ("_embedder", "_interpolator")

    def __init__(self, embedder: Embedder | None = None, interpolator: Interpolator | None = None) -> None:
        """Wire the embedding and interpolation steps; the defaults are the library's own."""
        self._embedder = Embedder() if embedder is None else embedder
        self._interpolator = Interpolator() if interpolator is None else interpolator

    ##### PRIVATE #####

    @staticmethod
    def _common_keys(embed: Embed) -> tuple[str, ...]:
        """`True` → default keys, `False` → none, a sequence → the declared keys."""
        match embed:
            case True:
                return DEFAULT_EMBED_KEYS
            case False:
                return ()
            case _:
                return tuple(embed)

    def _common_interpolate(self, tree: Jsonable, interpolate: Interpolate) -> Jsonable:
        """`False` → untouched, `True` → process environment, a mapping → those variables."""
        match interpolate:
            case False:
                return tree
            case True:
                return self._interpolator.run(tree)
            case _:
                return self._interpolator.run(tree, interpolate)

    @staticmethod
    def _common_root(root: str | Path | None, base: Path | None) -> Path:
        """`root=` wins; otherwise anchor on the source's directory; otherwise refuse loudly."""
        match root, base:
            case str() | Path() as anchor, _:
                return Path(anchor)
            case None, Path():
                return base
            case _:
                msg = "embed requires root= when the source carries no path to anchor relative references"
                raise FormatError(msg)

    def _common_tree(
        self,
        tree: Jsonable,
        *,
        registry: CodecRegistry,
        embed: Embed,
        root: str | Path | None,
        base: Path | None,
        interpolate: Interpolate,
    ) -> Jsonable:
        expanded = self._common_interpolate(tree, interpolate)
        keys = self._common_keys(embed)
        return self._embedder.run(expanded, keys, self._common_root(root, base), registry) if keys else expanded

    def _common_hook(self, node: Jsonable, hook: ObjectHook) -> Jsonable:
        match node:
            case dict():
                return hook({key: self._common_hook(value, hook) for key, value in node.items()})
            case list():
                return [self._common_hook(value, hook) for value in node]
            case _:
                return node

    def _common_finalize[T](
        self,
        tree: Jsonable,
        *,
        type: builtins.type[T] | None,
        strict: bool,
        object_hook: ObjectHook | None,
        dec_hook: DecHook | None,
    ) -> T | Jsonable:
        obj = tree if object_hook is None else self._common_hook(tree, object_hook)
        match type:
            case None if dec_hook is None:
                return obj
            case None:
                msg = "dec_hook requires a type= schema to validate against"
                raise FormatError(msg)
            case _ if self._common_pydantic(type):
                return self._common_validate(obj, type, strict=strict)
            case _:
                try:
                    return msgspec.convert(obj, type, strict=strict, dec_hook=dec_hook)
                except msgspec.ValidationError as exc:
                    msg = f"schema validation failed: {exc}"
                    raise LoadError(msg) from exc

    def _common_pydantic(self, type_: builtins.type) -> bool:
        """Whether `type_` or any generic arg is a pydantic model; otherwise msgspec converts."""
        return hasattr(type_, "__pydantic_validator__") or any(self._common_pydantic(arg) for arg in get_args(type_))

    def _common_validate[T](self, obj: Jsonable, type_: builtins.type[T], *, strict: bool) -> T:
        from pydantic import ValidationError  # noqa: PLC0415 — optional peer dependency, lazy by design

        try:
            return self._common_adapter(type_).validate_python(obj, strict=strict)
        except ValidationError as exc:
            msg = f"schema validation failed: {exc}"
            raise LoadError(msg) from exc

    @staticmethod
    @cache
    def _common_adapter[T](type_: builtins.type[T]) -> TypeAdapter[T]:
        from pydantic import TypeAdapter  # noqa: PLC0415 — optional peer dependency, lazy by design

        return TypeAdapter(type_)

    @staticmethod
    def _loads_resolve(source: Source, format: FormatLike | None) -> tuple[Format, bytes, Path | None]:
        match source:
            case Path():
                return FormatResolver.from_path(source, format), source.read_bytes(), source.parent
            case bytes():
                return FormatResolver.from_content(format, source), source, None
            case str():
                data = source.encode("utf-8")
                return FormatResolver.from_content(format, data), data, None
            case _:
                msg = f"unsupported source type {type(source).__name__!r}"
                raise FormatError(msg)

    @staticmethod
    def _loads_decode(registry: CodecRegistry, fmt: Format, data: bytes, *, sniffed: bool) -> Jsonable:
        try:
            return registry.get(fmt).loads(data)
        except LoadError as exc:
            if sniffed:
                msg = f"{exc} — the format was sniffed from content; pass format= explicitly if this is not JSON"
                raise LoadError(msg) from exc
            raise

    @staticmethod
    def _load_resolve(target: Target, format: FormatLike | None) -> tuple[Format, bytes, Path | None]:
        match target:
            case str() | Path() as name:
                path = Path(name)
                return FormatResolver.from_path(path, format), path.read_bytes(), path.parent
            case _:
                return FormatResolver.from_declared(format, "file handle"), target.read(), None

    ############################################################

    ##### PUBLIC #####

    def loads[T](
        self,
        source: Source,
        *,
        format: FormatLike | None,
        type: builtins.type[T] | None,
        strict: bool,
        registry: CodecRegistry,
        object_hook: ObjectHook | None,
        dec_hook: DecHook | None,
        embed: Embed,
        root: str | Path | None,
        interpolate: Interpolate,
    ) -> T | Jsonable:
        """Decode `source`; into `type` when a schema is given."""
        fmt, data, base = self._loads_resolve(source, format)
        decoded = self._loads_decode(registry, fmt, data, sniffed=format is None and not isinstance(source, Path))
        tree = self._common_tree(decoded, registry=registry, embed=embed, root=root, base=base, interpolate=interpolate)
        return self._common_finalize(tree, type=type, strict=strict, object_hook=object_hook, dec_hook=dec_hook)

    def load[T](
        self,
        target: Target,
        *,
        format: FormatLike | None,
        type: builtins.type[T] | None,
        strict: bool,
        registry: CodecRegistry,
        object_hook: ObjectHook | None,
        dec_hook: DecHook | None,
        embed: Embed,
        root: str | Path | None,
        interpolate: Interpolate,
    ) -> T | Jsonable:
        """Decode a file (a path, or an open binary handle); into `type` when a schema is given."""
        fmt, data, base = self._load_resolve(target, format)
        tree = self._common_tree(
            registry.get(fmt).loads(data), registry=registry, embed=embed, root=root, base=base, interpolate=interpolate
        )
        return self._common_finalize(tree, type=type, strict=strict, object_hook=object_hook, dec_hook=dec_hook)
