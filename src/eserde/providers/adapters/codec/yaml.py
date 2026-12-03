"""YAML codec — saphyr (YAML 1.2 core schema) via the native extension.

Anchors/aliases are expanded by the parser; multi-document streams are rejected.
"""

from __future__ import annotations

from typing import ClassVar

from eserde import _native
from eserde.models.shared.format import Format
from eserde.ports.providers.codec import NativeModulePort
from eserde.providers.adapters.codec.base import NativeCodecAdapter


class YamlCodecAdapter(NativeCodecAdapter[NativeModulePort]):
    """YAML 1.2 loader/dumper backed by the `saphyr` Rust crate."""

    format: ClassVar[Format] = Format.YAML
    backend = _native.yaml
