"""The primitive tree every codec decodes to and encodes from.

Serves 2 entities: logic, providers/adapters.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

type Jsonable = bool | int | float | str | list[Jsonable] | dict[str, Jsonable] | None
type JsonLike = bool | int | float | str | Sequence[JsonLike] | Mapping[str, JsonLike] | None
