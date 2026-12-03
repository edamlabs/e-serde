"""Typed reads into a decoded document: each step is a real check, so a test never indexes a bare `Jsonable`."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable


class Tree:
    """Walks a `Jsonable` tree by key and position, failing loudly where the shape differs."""

    ##### PUBLIC #####

    @staticmethod
    def at(node: Jsonable, *path: str | int) -> Jsonable:
        """The node under `path`: a `str` key steps into a mapping, an `int` into a list."""
        for step in path:
            match node, step:
                case dict() as mapping, str() as key:
                    node = mapping[key]
                case list() as items, int() as index:
                    node = items[index]
                case _:
                    msg = f"cannot step {step!r} into {type(node).__name__}"
                    raise TypeError(msg)
        return node

    @staticmethod
    def text(node: Jsonable, *path: str | int) -> str:
        """The string under `path`."""
        match Tree.at(node, *path):
            case str() as value:
                return value
            case other:
                msg = f"expected str at {path!r}, got {type(other).__name__}"
                raise TypeError(msg)

    @staticmethod
    def number(node: Jsonable, *path: str | int) -> float:
        """The number under `path`; a bool is not one."""
        match Tree.at(node, *path):
            case bool():
                msg = f"expected number at {path!r}, got bool"
                raise TypeError(msg)
            case int() | float() as value:
                return value
            case other:
                msg = f"expected number at {path!r}, got {type(other).__name__}"
                raise TypeError(msg)
