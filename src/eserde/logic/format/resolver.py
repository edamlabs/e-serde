"""Format resolution — from a path, a plain name or the bytes themselves."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from eserde.infra.errors import FormatError
from eserde.models.shared.format import Format
from eserde.ops.parser import parser_json_comment

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

_UTF8_BOM: Final = b"\xef\xbb\xbf"
_WHITESPACE: Final = b" \t\r\n\v\f"
### Comment probes look at the head only: jsonc documents announce themselves early.
_SNIFF_HEAD: Final = 4096
_EXTENSION_TO_FORMAT: Final[Mapping[str, Format]] = MappingProxyType(
    {
        ".json": Format.JSON,
        ".ndjson": Format.JSON,
        ".jsonl": Format.JSON,
        ".jsonc": Format.JSONC,
        ".yaml": Format.YAML,
        ".yml": Format.YAML,
        ".toml": Format.TOML,
        ".ini": Format.INI,
        ".cfg": Format.INI,
        ".conf": Format.INI,
        ".csv": Format.CSV,
        ".tsv": Format.TSV,
    }
)


class FormatResolver:
    """Resolves a `Format` from a file extension, a plain name or document content."""

    __slots__ = ()

    ##### PRIVATE #####

    @classmethod
    def _from_content_sniffed(cls, data: bytes) -> Format:
        match cls.sniff(data):
            case Format() as sniffed:
                return sniffed
            case _:
                msg = f"cannot infer format from content — pass format= ({' · '.join(Format)})"
                raise FormatError(msg)

    ############################################################

    ##### PUBLIC #####

    @classmethod
    def from_path(cls, path: Path, format: Format | str | None) -> Format:
        """The declared format, else the one the extension names; neither is refused."""
        match format, cls.detect(path):
            case None, None:
                msg = f"cannot detect format from path {path.name!r}"
                raise FormatError(msg)
            case None, Format() as detected:
                return detected
            case str() as declared, _:
                return cls.coerce(declared)

    @classmethod
    def from_content(cls, format: Format | str | None, data: bytes) -> Format:
        """The declared format, else the one the content sniffs to; neither is refused."""
        match format:
            case None:
                return cls._from_content_sniffed(data)
            case str() as declared:
                return cls.coerce(declared)

    @classmethod
    def from_declared(cls, format: Format | str | None, source_kind: str) -> Format:
        """The declared format; a source with nothing to infer it from (a handle) must declare it."""
        match format:
            case None:
                msg = f"format must be specified for {source_kind} source"
                raise FormatError(msg)
            case str() as declared:
                return cls.coerce(declared)

    @staticmethod
    def detect(path: Path) -> Format | None:
        """Format inferred from the file extension, `None` when no extension matches."""
        return _EXTENSION_TO_FORMAT.get(path.suffix.lower())

    @staticmethod
    def coerce(value: Format | str) -> Format:
        """A `Format` member from itself or its plain-string name; anything else is rejected loudly."""
        try:
            return Format(value)
        except ValueError:
            msg = f"unknown format {value!r} — expected one of: {' · '.join(Format)}"
            raise FormatError(msg) from None

    @classmethod
    def sniff(cls, data: bytes) -> Format | None:
        """Strict content sniffing: answers only where no doubt is possible.

        Only JSON objects are sniffable: `{` (whitespace tolerated) immediately followed by
        `"` cannot be YAML flow (bare keys), TOML, INI or CSV. Comments in the head resolve
        the JSON-vs-JSONC tie — JSONC parses pure JSON too, so a false JSONC is harmless
        while a false JSON would break. Everything else — bare arrays included: `[` is both
        a JSON array and a TOML/INI section — is refused by design and must declare its
        format. New formats join by widening this table, never the facade.
        """
        body = data.removeprefix(_UTF8_BOM).lstrip(_WHITESPACE)
        match body[:1]:
            case b"/" if body[:2] in (b"//", b"/*"):
                return Format.JSONC
            case b"{":
                match body[1:].lstrip(_WHITESPACE)[:1]:
                    case b"/":
                        return Format.JSONC
                    case b'"' | b"}":
                        return Format.JSONC if parser_json_comment(body[:_SNIFF_HEAD]) else Format.JSON
                    case _:
                        return None
            case _:
                return None
