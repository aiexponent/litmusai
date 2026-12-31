"""A COLUMNS value that no terminal has must not empty the output, or make it endless."""

from __future__ import annotations

import os
import re
import subprocess
import sys

import pytest
import typer.main

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app


def litmus(columns: str | None, *args: str) -> tuple[int, str, str]:
    env = os.environ | {"PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}
    env.pop("COLUMNS", None)
    if columns is not None:
        env["COLUMNS"] = columns
    result = subprocess.run(
        [sys.executable, "-m", "litmusai", *args],
        env=env, capture_output=True, encoding="utf-8", timeout=60, check=False,
    )  # fmt: skip
    return result.returncode, result.stdout, result.stderr


@pytest.mark.parametrize(
    "args",
    [
        ("screen", "--describe", "Emotion recognition of employees in the workplace"),
        ("ruleset-info",),
        ("diff-ruleset", str(DEFAULT_RULESET_PATH), str(DEFAULT_RULESET_PATH)),
        ("screen", "--help"),
        ("screen", "--no-such-option"),
    ],
    ids=lambda args: " ".join(args)[:20],
)
def test_an_unusable_width_is_ignored(args: tuple[str, ...]) -> None:
    expected = litmus(None, *args)
    assert (expected[1] + expected[2]).strip()
    for columns in ("0", "000", "1", "-1", "99999999999", "wide", ""):
        assert litmus(columns, *args) == expected, columns


def test_a_usable_width_is_kept() -> None:
    wide = litmus("200", "screen", "--help")[1]
    assert max(map(len, wide.splitlines())) > 100


def test_no_help_text_shows_an_internal_id() -> None:
    group = typer.main.get_command(app)
    for name in ("", *group.commands):  # type: ignore[attr-defined]
        text = litmus("200", *([name] if name else []), "--help")[1]
        assert text
        assert not re.search(r"\b(N?FR|AC|US|PRD|G|D|R|L)-?\d|PRD", text), name
