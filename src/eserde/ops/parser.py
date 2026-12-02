"""Parsing primitives, agnostic of the product."""

from __future__ import annotations

import re
from typing import Final

_JSON_TOKEN: Final = re.compile(rb'"(?:[^"\\]|\\.)*"|//[^\n]*|/\*.*?\*/', re.DOTALL)


def parser_json_comment(head: bytes) -> bool:
    """Whether a JSON text holds a comment: a `//` or `/* */` inside a string value is not one."""
    return any(token.group(0)[:1] == b"/" for token in _JSON_TOKEN.finditer(head))
