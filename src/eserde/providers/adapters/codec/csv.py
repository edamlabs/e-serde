"""CSV codec — `csv` crate (BurntSushi, RFC 4180) via the native extension.

Documents decode to `list[dict]`: the header names the columns and every column is
type-inferred across its values exactly like polars (empty fields are `null`,
integers past i64 stay exact, bools demote mixed columns to strings). Encoding
requires a non-empty list of uniform mappings; the first record's keys are the header.

Streaming (`iloads`/`idumps`) iterates one record at a time; without the whole file
the inference is per cell, so mixed-kind columns may vary row to row.
"""

from __future__ import annotations

from typing import ClassVar

from eserde import _native
from eserde.models.shared.format import Format
from eserde.providers.adapters.codec.base import CsvStreamingAdapter


class CsvCodecAdapter(CsvStreamingAdapter):
    """RFC 4180 loader/dumper backed by the `csv` Rust crate, comma-delimited."""

    format: ClassVar[Format] = Format.CSV
    backend = _native.csv
