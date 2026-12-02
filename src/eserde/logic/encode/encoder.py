"""Jsonable encoder — canonicalizes arbitrary Python objects to a JSON-compatible tree.

Leaf transforms live in a `functools.singledispatch` registry; the container walk lives
in `Encoder`, so per-call hooks thread through the traversal without global state:
`encoders` wins on exact type before any built-in rule, `default` is the last-resort
fallback for unknown types (json/orjson semantics). Output is safe to feed into any
backend `dumps`.
"""

from __future__ import annotations

import base64
import dataclasses
from collections.abc import Callable, Mapping
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from functools import singledispatch
from pathlib import PurePath
from typing import TYPE_CHECKING, Any, Final, overload
from uuid import UUID

import msgspec

from eserde.infra.errors import EncoderError
from eserde.logic.encode.ports import DumpablePort

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable, JsonLike

type Leaf = Callable[..., Any]
type Default = Leaf
type Encoders = Mapping[type, Leaf]

_PASSTHROUGH: Final[frozenset[type]] = frozenset({bool, int, float, str})


##### PRIVATE #####


@dataclasses.dataclass(frozen=True, slots=True)
class _Hooks:
    """The per-call hooks threaded through one walk."""

    default: Default | None = None
    encoders: Encoders = dataclasses.field(default_factory=dict)


@singledispatch
def _leaf[T](obj: T) -> JsonLike:
    """Duck-typed models the walk cannot consume: pydantic (optional peer), dataclass."""
    match obj:
        case DumpablePort() as model:
            return model.model_dump(mode="json")
        case _ if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return dataclasses.asdict(obj)
        case _:
            msg = f"cannot encode object of type {type(obj).__name__!r}"
            raise EncoderError(msg)


@_leaf.register(bytes)
@_leaf.register(bytearray)
def _leaf_bytes(obj: bytes | bytearray) -> str:
    return base64.b64encode(obj).decode("ascii")


@_leaf.register(datetime)
@_leaf.register(date)
@_leaf.register(time)
def _leaf_temporal(obj: datetime | date | time) -> str:
    return obj.isoformat()


@_leaf.register(timedelta)
def _leaf_timedelta(obj: timedelta) -> float:
    return obj.total_seconds()


@_leaf.register(UUID)
@_leaf.register(PurePath)
@_leaf.register(Decimal)
def _leaf_textual(obj: UUID | PurePath | Decimal) -> str:
    return str(obj)


@_leaf.register(complex)
def _leaf_complex(obj: complex) -> dict[str, Jsonable]:
    return {"real": obj.real, "imag": obj.imag}


@_leaf.register(Enum)
def _leaf_enum(obj: Enum) -> JsonLike:
    return obj.value


##### PUBLIC #####


class Encoder:
    """Callable entry point: normalize `obj` into a Jsonable tree.

    `encoders` intercepts by exact type ahead of every built-in; `default` is consulted
    only when nothing matched, and its result is re-walked. `register` keeps the global
    `functools.singledispatch` extension point.
    """

    __slots__ = ()

    ##### PRIVATE #####

    def _call_walk[T](self, obj: T, hooks: _Hooks) -> Jsonable:
        match obj:
            case None | bool() | int() | float() | str() if obj is None or type(obj) in _PASSTHROUGH:
                return obj
            case _ if (custom := hooks.encoders.get(type(obj))) is not None:
                return self._call_walk(custom(obj), hooks)
            case Mapping():
                return {self._call_key(key, hooks): self._call_walk(value, hooks) for key, value in obj.items()}
            case list() | tuple() | set() | frozenset() | range():
                return [self._call_walk(item, hooks) for item in obj]
            case msgspec.Struct():
                ### msgspec keeps the Struct's own config (rename, tags, omit_defaults); what it cannot encode inside
                ### it comes back through the same walk, so `encoders` and `default` reach every field.
                return msgspec.to_builtins(obj, enc_hook=lambda inner: self._call_walk(inner, hooks))
            case _:
                return self._call_walk(self._call_leaf(obj, hooks), hooks)

    def _call_leaf[T](self, obj: T, hooks: _Hooks) -> JsonLike:
        try:
            return _leaf(obj)
        except EncoderError:
            if hooks.default is None:
                raise
            return hooks.default(obj)

    def _call_key[T](self, key: T, hooks: _Hooks) -> str:
        match key:
            case str():
                return str(key)
            case bool() | int() | float():
                return str(key)
            case None:
                return "null"
            case _:
                return str(self._call_walk(key, hooks))

    ############################################################

    ##### PUBLIC #####

    def __call__[T](self, obj: T, *, default: Default | None = None, encoders: Encoders | None = None) -> Jsonable:
        """The Jsonable tree of `obj`."""
        return self._call_walk(obj, _Hooks(default=default, encoders=encoders or {}))

    @overload
    def register(self, cls: type, func: None = None) -> Callable[[Leaf], Leaf]: ...

    @overload
    def register(self, cls: type, func: Leaf) -> Leaf: ...

    def register(self, cls: type, func: Leaf | None = None) -> Leaf | Callable[[Leaf], Leaf]:
        """Bind a leaf transform for `cls`; `register(cls)` is a decorator, like `singledispatch.register`."""
        return _leaf.register(cls, func)


encode = Encoder()
