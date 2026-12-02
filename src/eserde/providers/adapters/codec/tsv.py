"""TSV codec — the `csv` crate, tab-delimited, via the native extension. Semantics as in `csv.py`."""

from __future__ import annotations

from typing import ClassVar

from eserde import _native
from eserde.models.shared.format import Format
from eserde.providers.adapters.codec.base import CsvStreamingAdapter


class TsvCodecAdapter(CsvStreamingAdapter):
    """RFC 4180 loader/dumper backed by the `csv` Rust crate, tab-delimited."""

    format: ClassVar[Format] = Format.TSV
    backend = _native.tsv
