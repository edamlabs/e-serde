"""Payload corpora seeded from `tests/resources/sample.*` — one source of truth.

The `1kb` tier IS the canonical sample file (a real config, every rival parses it).
`100kb` and `10mb` replicate the sample's `entries` (or `[entry.*]` sections in INI)
until the rendered payload hits the target size, so the scaled corpora keep the exact
rich type-mix of the fixture. Rendering stays neutral (stdlib json, pyyaml, rtoml);
TOML drops the `null_value` key — the format has no null, see `test_resources.py`.
"""

from __future__ import annotations

import configparser
import csv
import io
import json
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

import rtoml
import yaml

from eserde import Format
from eserde.models.shared.jsonable import Jsonable, JsonLike

if TYPE_CHECKING:
    from collections.abc import Callable

type Size = str

_SIZES: dict[Size, int] = {"1kb": 1_024, "100kb": 102_400, "10mb": 10_485_760}
_RESOURCE_NAMES: dict[Format, str] = {
    Format.JSON: "sample.json",
    Format.JSONC: "sample.jsonc",
    Format.YAML: "sample.yaml",
    Format.TOML: "sample.toml",
    Format.INI: "sample.ini",
    Format.CSV: "sample.csv",
    Format.TSV: "sample.tsv",
}

_TABLE: list[dict[str, Jsonable]] = [
    {
        "sku": "VLN-001",
        "name": "Silmaril shard",
        "qty": 3,
        "price": 9.9,
        "active": True,
        "notes": None,
        "checksum": 9_007_199_254_740_993,
    },
    {
        "sku": "VLN-002",
        "name": 'Gauntlet, "of" Fëanor',
        "qty": -1,
        "price": None,
        "active": False,
        "notes": "handle\nwith\ncare",
        "checksum": 12345678901234567890123,
    },
    {
        "sku": "LOT-014",
        "name": "Mithril ring",
        "qty": 12,
        "price": 42.0,
        "active": True,
        "notes": 'says "hello", world',
        "checksum": 42,
    },
    {
        "sku": "LOT-015",
        "name": "Phial of Eärendil",
        "qty": 0,
        "price": 7.25,
        "active": False,
        "notes": None,
        "checksum": -99999999999999999999999,
    },
    {
        "sku": "NRD-001",
        "name": "colon: inside",
        "qty": 7,
        "price": None,
        "active": True,
        "notes": "ux, ördög, 日本語",
        "checksum": 1,
    },
]


type Rows = list[dict[str, Jsonable]]
type Sections = dict[str, dict[str, str]]
type Doc = dict[str, Jsonable]


class _CaseParser(configparser.ConfigParser):
    """A `ConfigParser` that keeps the case of its keys."""

    def optionxform(self, optionstr: str) -> str:
        """The key as written."""
        return optionstr


def _csv_cell(value: Jsonable) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _csv_render(rows: Rows, delimiter: str) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    writer.writerow(rows[0])
    writer.writerows([_csv_cell(value) for value in row.values()] for row in rows)
    return buf.getvalue().encode()


def _resource(fmt: Format) -> Path:
    return Path(__file__).resolve().parents[1] / "resources" / _RESOURCE_NAMES[fmt]


def _read_ini(data: bytes) -> Sections:
    parser = _CaseParser()
    parser.read_string(data.decode())
    return {section: dict(parser[section]) for section in parser.sections()}


def _drop_nulls(obj: Jsonable) -> Jsonable:
    if isinstance(obj, dict):
        return {key: _drop_nulls(value) for key, value in obj.items() if value is not None}
    if isinstance(obj, list):
        return [_drop_nulls(value) for value in obj]
    return obj


def _clone(value: Jsonable, generation: int) -> Jsonable:
    """Copy of a sample node, shifting identity-bearing strings by replication round."""
    if isinstance(value, dict):
        return {key: _clone(item, generation) for key, item in value.items()}
    if isinstance(value, list):
        return [_clone(item, generation) for item in value]
    if isinstance(value, str) and "-" in value:
        return f"{value}-{generation}"
    return value


@cache
def _base_doc(fmt: Format) -> Doc:
    tree: Doc = json.loads(_resource(Format.JSON).read_bytes())
    pruned = _drop_nulls(tree)
    return pruned if fmt is Format.TOML and isinstance(pruned, dict) else tree


def _scale_rows(reps: int) -> Rows:
    return [
        {**row, "sku": f"{row['sku']}-{gen:03d}", "qty": int(str(row["qty"])) + gen}
        for gen in range(reps + 1)
        for row in _TABLE
    ]


def _scale_sections(base: Sections, reps: int) -> Sections:
    scaled = {key: value for key, value in base.items() if not key.startswith("entry.")}
    sections = {key: value for key, value in base.items() if key.startswith("entry.")}
    for generation in range(reps):
        for name, fields in sections.items():
            clone = {key: (f"{value}-{generation}" if key == "name" else value) for key, value in fields.items()}
            scaled[f"{name}-{generation:03d}" if generation else name] = clone
    return scaled


def _scale_doc(base: Doc, reps: int) -> Doc:
    entries = base["entries"]
    assert isinstance(entries, list)
    grown = [dict(entry) for entry in entries if isinstance(entry, dict)] + [
        _clone(entry, gen) for gen in range(1, reps) for entry in entries
    ]
    return {**base, "entries": grown}


@cache
def _base_tree(fmt: Format) -> JsonLike:
    match fmt:
        case Format.CSV | Format.TSV:
            return [dict(row) for row in _TABLE]
        case Format.INI:
            return _read_ini(_resource(fmt).read_bytes())
        case _:
            return _base_doc(fmt)


def _scale(fmt: Format, reps: int) -> JsonLike:
    if fmt in (Format.CSV, Format.TSV):
        return _scale_rows(reps)
    if fmt is Format.INI:
        return _scale_sections(_read_ini(_resource(fmt).read_bytes()), reps)
    return _scale_doc(_base_doc(fmt), reps)


def _json_render(tree: JsonLike) -> bytes:
    return json.dumps(tree, ensure_ascii=False, separators=(",", ":")).encode()


def _jsonc_render(tree: JsonLike) -> bytes:
    lines = json.dumps(tree, indent=1, ensure_ascii=False).splitlines()
    out: list[str] = ["// e-serde jsonc benchmark payload"]
    for offset, line in enumerate(lines):
        if offset and offset % 12 == 0:
            out.append(f"  // section {offset // 12}")
        out.append(line)
    return "\n".join(out).encode()


def _yaml_render(tree: JsonLike) -> bytes:
    return yaml.safe_dump(tree, allow_unicode=True, default_flow_style=False, sort_keys=False).encode()


def _toml_render(tree: JsonLike) -> bytes:
    return rtoml.dumps(tree).encode()


def _ini_render(tree: Sections) -> bytes:
    parser = _CaseParser()
    parser.read_dict(tree)
    buf = io.StringIO()
    parser.write(buf)
    return buf.getvalue().encode()


_DOC_RENDERERS: dict[Format, Callable[[JsonLike], bytes]] = {
    Format.JSON: _json_render,
    Format.JSONC: _jsonc_render,
    Format.YAML: _yaml_render,
    Format.TOML: _toml_render,
}


def _render(fmt: Format, reps: int) -> bytes:
    match fmt:
        case Format.CSV | Format.TSV:
            return _csv_render(_scale_rows(reps), "," if fmt is Format.CSV else "\t")
        case Format.INI:
            return _ini_render(_scale_sections(_read_ini(_resource(fmt).read_bytes()), reps))
        case _:
            return _DOC_RENDERERS[fmt](_scale_doc(_base_doc(fmt), reps))


@cache
def _reps_for(fmt: Format, size: Size) -> int:
    target = _SIZES[size]
    reps = max(1, target // max(len(_resource(Format.JSON).read_bytes()), 1))
    length = len(_render(fmt, reps))
    for _ in range(8):
        if target <= length <= target * 1.25:
            break
        if length < target:
            reps += max(1, int(reps * target / length * 0.9))
        else:
            reps = max(1, int(reps * target / length * 1.1))
        length = len(_render(fmt, reps))
    return reps


@cache
def payload(fmt: Format, size: Size) -> bytes:
    """Cached bytes every loader rival must parse; `1kb` is the real sample file."""
    if size == "1kb":
        return _resource(fmt).read_bytes()
    return _render(fmt, _reps_for(fmt, size))


@cache
def source_tree(fmt: Format, size: Size) -> JsonLike:
    """Cached dict every dump rival must serialize (same shape as `payload`)."""
    return _base_tree(fmt) if size == "1kb" else _scale(fmt, _reps_for(fmt, size))


def sizes() -> tuple[Size, ...]:
    """Benchmark size buckets, small to large."""
    return tuple(_SIZES)
