"""The value shapes of the document verbs: what they read, write and accept."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, BinaryIO

from eserde.models.shared.format import Format
from eserde.models.shared.jsonable import Jsonable

type Source = bytes | str | Path
type Target = str | Path | BinaryIO
type FormatLike = Format | str
type ObjectHook = Callable[[dict[str, Jsonable]], Jsonable]
type DecHook = Callable[[type, Jsonable], Any]
type Embed = Sequence[str] | bool
type Interpolate = Mapping[str, str] | bool
