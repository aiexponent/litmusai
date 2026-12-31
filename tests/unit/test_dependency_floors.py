"""L17: a dependency range must not allow versions with which the CLI does not screen."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
import typer
from packaging.requirements import Requirement
from packaging.version import Version
from typer.testing import CliRunner

from litmusai.cli.main import _LOWEST_TYPER, app

ROOT = Path(__file__).resolve().parents[2]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
DECLARED = {r.name: r for r in map(Requirement, PROJECT["dependencies"])}

# Do not lower one without running every case of tests/integration/test_process_exit_codes.py
# on each typer release from the new floor, with each click release from its floor.
# typer 0.12 with click 8.3: no screen runs and `litmus screen` exits 0.
# typer 0.12 to 0.15 with click 8.2: --help and usage errors crash.
# typer 0.16.0 to 0.17.4 with click 8.3: `litmus export` without --output exits 0.
PROVEN = {"typer": "0.18.0", "click": "8.1"}


def floor(requirement: Requirement) -> Version:
    lowest = [Version(s.version) for s in requirement.specifier if s.operator == ">="]
    assert len(lowest) == 1, f"{requirement} needs one >= bound"
    return lowest[0]


@pytest.mark.parametrize("name", PROVEN)
def test_floor_is_not_below_the_proven_one(name: str) -> None:
    assert floor(DECLARED[name]) >= Version(PROVEN[name])


def test_ci_installs_the_declared_floors() -> None:
    text = (ROOT / "tests" / "constraints" / "lowest.txt").read_text(encoding="utf-8")
    pins = {n: Version(v) for n, v in re.findall(r"^([\w-]+)==(\S+)$", text, re.MULTILINE)}
    floors = {name: floor(requirement) for name, requirement in DECLARED.items()}
    floors["structlog"] = max(floors["structlog"], Version("24.1.0"))  # 24.0 was never released
    assert pins == floors


def test_the_check_at_start_uses_the_declared_floor() -> None:
    assert Version(".".join(map(str, _LOWEST_TYPER))) == floor(DECLARED["typer"])


@pytest.mark.parametrize("args", [["screen", "system.yaml"], ["--version"], ["--help"], []])
@pytest.mark.parametrize("version", ["0.12.5", "0.17.4"])
def test_an_older_typer_stops_every_command(
    args: list[str], version: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(typer, "__version__", version)
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == (
        f"Error in the installation: typer {version} is too old, and LitmusAI needs 0.18 or newer. "
        'Fix: run pip install --upgrade "typer>=0.18", then pip check.\n'
    )


@pytest.mark.parametrize("version", ["", "unknown", "v0.12.5", "1!0.12.5", None])
def test_a_typer_version_that_cannot_be_read_stops_every_command(
    version: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(typer, "__version__", version)
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == (
        "Error in the installation: the typer version is not readable, and LitmusAI needs 0.18 "
        'or newer. Fix: run pip install --upgrade "typer>=0.18", then pip check.\n'
    )


def test_a_typer_without_a_version_stops_every_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(typer, "__version__")
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 2
    assert "the typer version is not readable" in result.stderr


@pytest.mark.parametrize("version", ["0.18.0", "0.18.0rc1", "0.35.0", "1.0.0"])
def test_the_floor_and_newer_run(version: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(typer, "__version__", version)
    assert CliRunner().invoke(app, ["--version"]).exit_code == 0
