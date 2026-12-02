"""What the encoder asks of the objects it meets."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from eserde.models.shared.jsonable import Jsonable


@runtime_checkable
class DumpablePort(Protocol):
    """A pydantic-style model: it dumps itself into a JSON-mode primitive tree."""

    def model_dump(self, *, mode: str) -> Jsonable:
        """The model as a primitive tree."""
        ...
