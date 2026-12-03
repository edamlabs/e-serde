"""e-serde — fast, type-safe structured data loading with pluggable codecs.

The one façade in the tree: `import eserde; eserde.loads(...)`. Everything else is
reached through its path (`eserde.providers.adapters.codec.yaml`), never re-exported.
"""

from importlib.metadata import PackageNotFoundError, version

from eserde.deps import CodecDeps
from eserde.infra.errors import (
    CodecError,
    DumpError,
    EncoderError,
    FormatError,
    LoaderError,
    LoadError,
)
from eserde.logic.codec.registry import CodecRegistry, default_registry
from eserde.logic.document.api import (
    adump,
    adumps,
    aidumps,
    ailoads,
    aload,
    aloads,
    dump,
    dumps,
    edit_toml,
    idumps,
    iloads,
    load,
    loads,
)
from eserde.logic.format.bank import STANDARDS, Feature
from eserde.models.shared.format import Format

CodecDeps.wire(default_registry)

try:
    __version__: str = version("e-serde")
except PackageNotFoundError:
    __version__ = "0.0.0+dev"

__all__ = [
    "STANDARDS",
    "CodecError",
    "CodecRegistry",
    "DumpError",
    "EncoderError",
    "Feature",
    "Format",
    "FormatError",
    "LoadError",
    "LoaderError",
    "__version__",
    "adump",
    "adumps",
    "aidumps",
    "ailoads",
    "aload",
    "aloads",
    "default_registry",
    "dump",
    "dumps",
    "edit_toml",
    "idumps",
    "iloads",
    "load",
    "loads",
]
