"""CLI smoke test: version line and format-to-backend table."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eserde.main import main

if TYPE_CHECKING:
    import pytest


async def test_main_reports_backends(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    out = capsys.readouterr().out
    assert out.startswith("e-serde ")
    for line in ("json", "jsonc", "yaml", "toml", "ini"):
        assert line in out
