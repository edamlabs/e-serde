"""TomlEdit coverage — format-preserving read, write and render."""

from __future__ import annotations

import difflib
import tomllib
from typing import TYPE_CHECKING

import pytest

import eserde
from eserde.infra.errors import DumpError, LoadError
from eserde.logic.document.api import edit_toml
from eserde.logic.edit.toml import TomlEdit

if TYPE_CHECKING:
    from pathlib import Path

    from eserde.models.shared.jsonable import Jsonable


def changed_lines(before: str, after: str) -> list[str]:
    return [d for d in difflib.ndiff(before.splitlines(), after.splitlines()) if d[0] in "+-"]


async def test_render_untouched_is_byte_identical(edit_text: str) -> None:
    assert edit_toml(edit_text).render() == edit_text


async def test_edit_set_add_delete_keeps_comments_and_untouched_bytes(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    doc["server.port"] = 9090
    doc["server.workers"] = 4
    del doc["debug"]
    out = doc.render()

    assert sorted(changed_lines(edit_text, out)) == [
        "+ port = 9090",
        "+ workers = 4",
        "- debug = false",
        "- port = 8080",
    ]
    assert tomllib.loads(out)["server"] == {
        "host": "10.0.0.1",
        "port": 9090,
        "workers": 4,
        "tls": {"enabled": True, "cert": "a.pem"},
    }
    assert "debug" not in tomllib.loads(out)
    assert all(
        c in out
        for c in (
            "# Service configuration.",
            "# inline on title",
            "# bind everywhere",
            "# the workers",
            "# trailing comment at the end",
        )
    )


async def test_edit_set_existing_keeps_inline_comment(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    doc["title"] = "renamed"
    assert 'title = "renamed"   # inline on title' in doc.render()


async def test_get_nested_and_tuple_paths(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    assert doc["server.tls.enabled"] is True
    assert doc["server", "tls", "cert"] == "a.pem"
    assert doc["worker", 1, "name"] == "beta"
    assert doc["worker"] == [
        {"name": "alpha", "threads": 2},
        {"name": "beta", "threads": 4},
    ]


async def test_table_view_writes_through(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    server = doc["server"]
    assert isinstance(server, TomlEdit)
    assert server["port"] == 8080
    assert list(server) == ["host", "port", "tls"]
    server["port"] = 1
    assert tomllib.loads(doc.render())["server"]["port"] == 1


async def test_set_creates_missing_tables(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    doc["cache.redis.ttl"] = 30
    out = doc.render()
    assert out == edit_text.replace("# trailing", "[cache.redis]\nttl = 30\n\n# trailing")
    assert tomllib.loads(out)["cache"] == {"redis": {"ttl": 30}}


async def test_set_mapping_and_list_values(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    doc["limits"] = {"rate": 1.5, "tags": ["a", "b"]}
    doc["worker", 0, "env"] = {"A": "1"}
    parsed = tomllib.loads(doc.render())
    assert parsed["limits"] == {"rate": 1.5, "tags": ["a", "b"]}
    assert parsed["worker"][0]["env"] == {"A": "1"}


async def test_delete_in_array_of_tables(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    del doc["worker", 0]
    assert [w["name"] for w in tomllib.loads(doc.render())["worker"]] == ["beta"]


async def test_mapping_protocol(edit_text: str) -> None:
    doc = edit_toml(edit_text)
    assert "server" in doc
    assert "nope" not in doc
    assert len(doc) == 4
    assert doc.get("nope", 7) == 7
    with pytest.raises(KeyError):
        doc["nope"]
    with pytest.raises(KeyError):
        del doc["server.nope"]


async def test_entry_accepts_bytes_and_path(edit_text: str, tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text(edit_text, encoding="utf-8")
    assert edit_toml(edit_text.encode()).render() == edit_text
    assert edit_toml(path).render() == edit_text
    assert eserde.edit_toml(path).render() == edit_text


async def test_invalid_toml_raises_load_error() -> None:
    with pytest.raises(LoadError):
        edit_toml("a = = 1")


@pytest.mark.parametrize(
    "value", [None, {"a": None}, [1, None], 2**70], ids=["none", "nested-none", "list-none", "bigint"]
)
async def test_set_unrepresentable_raises_dump_error(edit_text: str, value: Jsonable) -> None:
    doc = edit_toml(edit_text)
    with pytest.raises(DumpError):
        doc["x"] = value
    assert doc.render() == edit_text


@pytest.mark.parametrize(
    "text",
    [
        "a=1",
        "a = 1 # c",
        "[t]\nb=2",
        "a=1\r\nb = 2\r\n",
        '# c\r\n[t]\r\nx = """a\r\nb"""\r\n',
        "﻿a=1\n",
        "",
        "a=1\n\n\n",
    ],
    ids=[
        "no-final-newline",
        "inline-comment",
        "table-no-final-newline",
        "crlf",
        "crlf-multiline",
        "bom",
        "empty",
        "trailing-blank",
    ],
)
async def test_render_untouched_framing_byte_identical(text: str) -> None:
    assert edit_toml(text).render() == text


async def test_edit_keeps_crlf_and_missing_final_newline() -> None:
    doc = edit_toml("a = 1 # c\r\nb = 2")
    doc["b"] = 3
    doc["c"] = 4
    assert doc.render() == "a = 1 # c\r\nb = 3\r\nc = 4"
