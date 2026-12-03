"""Document encoding — normalize through the Jsonable encoder, then hand the tree to the format's codec."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from eserde.logic.encode.encoder import encode
from eserde.logic.format.resolver import FormatResolver

if TYPE_CHECKING:
    from eserde.logic.codec.registry import CodecRegistry
    from eserde.logic.document.models import FormatLike, Target
    from eserde.logic.encode.encoder import Default, Encoders
    from eserde.models.shared.format import Format


class DocumentDumper:
    """Encodes values into documents and files."""

    __slots__ = ()

    ##### PRIVATE #####

    @staticmethod
    def _dump_format(target: Target, format: FormatLike | None) -> Format:
        match target:
            case str() | Path() as name:
                return FormatResolver.from_path(Path(name), format)
            case _:
                return FormatResolver.from_declared(format, "file handle")

    ############################################################

    ##### PUBLIC #####

    def dumps[T](
        self,
        obj: T,
        *,
        format: FormatLike,
        registry: CodecRegistry,
        default: Default | None,
        encoders: Encoders | None,
    ) -> bytes:
        """Encode `obj` to bytes in `format`, normalizing through the Jsonable encoder first."""
        return registry.get(FormatResolver.coerce(format)).dumps(encode(obj, default=default, encoders=encoders))

    def dump[T](
        self,
        obj: T,
        target: Target,
        *,
        format: FormatLike | None,
        registry: CodecRegistry,
        default: Default | None,
        encoders: Encoders | None,
    ) -> None:
        """Encode `obj` straight into a file. Format inferred from the path; handles require it."""
        data = self.dumps(
            obj, format=self._dump_format(target, format), registry=registry, default=default, encoders=encoders
        )
        match target:
            case str() | Path() as name:
                Path(name).write_bytes(data)
            case _:
                target.write(data)
