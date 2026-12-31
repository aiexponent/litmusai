"""The exit codes of the installed command, each from a process of its own.

CI also runs this file alone with the lowest supported dependencies. It must not
import typer or click: their test runner needs a newer click than the package does.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def litmus(*args: str, folder: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "litmusai", *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        cwd=folder,
    )


@pytest.mark.parametrize(
    ("args", "code", "shown"),
    [
        (["screen", str(EXAMPLES / "example-red.yaml")], 1, "Overall verdict: RED"),
        (["screen", str(EXAMPLES / "example-clear.yaml")], 0, "Overall verdict: CLEAR"),
        (["screen", "starter.yaml"], 4, "Screening status: INCOMPLETE"),
        (["screen", "missing.yaml"], 2, "missing.yaml"),
        (["screen", str(EXAMPLES / "example-red.yaml"), "--fail-on", "redd"], 2, "'amber', 'none'"),
        (["--version"], 0, "litmusai "),
        (["--help"], 0, "Exit codes"),
    ],
    ids=["red", "clear", "starter", "missing", "bad-threshold", "version", "help"],
)
def test_exit_code_and_output(args: list[str], code: int, shown: str, tmp_path: Path) -> None:
    assert litmus("init", "--output", "starter.yaml", folder=tmp_path).returncode == 0
    result = litmus(*args, folder=tmp_path)
    output = result.stdout + result.stderr
    assert result.returncode == code, output
    # The text too: with typer 0.12 and click 8.3 the clear file exited 0 unscreened.
    assert shown in output
    assert "unexpected" not in output
