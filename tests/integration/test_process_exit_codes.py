"""The exit codes of the installed command, each from a process of its own.

CI also runs this file alone with the lowest supported dependencies. It must not
import typer or click: their test runner needs a newer click than the package does.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import sysconfig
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
        ([], 2, "Usage"),
        (["./starter.yaml"], 2, "Usage"),
    ],
    ids=[
        "red",
        "clear",
        "starter",
        "missing",
        "bad-threshold",
        "version",
        "help",
        "bare",
        "no-command",
    ],
)
def test_exit_code_and_output(args: list[str], code: int, shown: str, tmp_path: Path) -> None:
    assert litmus("init", "--output", "starter.yaml", folder=tmp_path).returncode == 0
    result = litmus(*args, folder=tmp_path)
    output = result.stdout + result.stderr
    assert result.returncode == code, output
    # The text too: with typer 0.12 and click 8.3 the clear file exited 0 unscreened.
    assert shown in output
    assert "unexpected" not in output


# click and typer derive the name from the program: the script, the script on Windows, python -m.
COMPLETION_VARIABLES = (
    "_LITMUS_COMPLETE",
    "_LITMUS.EXE_COMPLETE",
    "_PYTHON _M LITMUSAI_COMPLETE",
)


@pytest.mark.parametrize("entry", ["script", "module"])
@pytest.mark.parametrize(
    "value", ["source_bash", "source_zsh", "source_fish", "complete_bash", "junk"]
)
def test_a_completion_variable_changes_nothing(entry: str, value: str, tmp_path: Path) -> None:
    script = shutil.which("litmus", path=sysconfig.get_path("scripts"))
    assert script is not None
    command = [script] if entry == "script" else [sys.executable, "-m", "litmusai"]
    folder = tmp_path / "declarations"
    folder.mkdir()
    shutil.copy(EXAMPLES / "example-red.yaml", folder)
    report = tmp_path / "report.json"
    for args, code, shown in [
        (["screen", str(EXAMPLES / "example-red.yaml"), "-o", str(report)], 1, "verdict: RED"),
        (["screen", str(EXAMPLES / "example-clear.yaml")], 0, "Overall verdict: CLEAR"),
        (["portfolio", str(folder)], 0, "Files: 1."),
        (["--version"], 0, "litmusai "),
    ]:
        result = subprocess.run(
            [*command, *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            cwd=tmp_path,
            env=os.environ | dict.fromkeys(COMPLETION_VARIABLES, value),
        )
        output = result.stdout + result.stderr
        assert result.returncode == code, output
        assert shown in output
    written = json.loads(report.read_text(encoding="utf-8"))
    assert written["summary"]["overall_verdict"] == "red"
