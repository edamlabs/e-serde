"""TOML codec — `toml` crate (rust-toml org, spec 1.1) via the native extension.

Datetime literals decode to ISO-8601 strings; `msgspec.convert` re-types them to
`datetime` when a schema asks for it. Null has no TOML representation and fails dumps.
"""

from __future__ import annotations

from typing import ClassVar

from eserde import _native
from eserde.models.shared.format import Format
from eserde.ports.providers.codec import NativeModulePort
from eserde.providers.adapters.codec.base import NativeCodecAdapter


class TomlCodecAdapter(NativeCodecAdapter[NativeModulePort]):
    """TOML loader/dumper backed by the official `toml` Rust crate."""

    format: ClassVar[Format] = Format.TOML
    backend = _native.toml
