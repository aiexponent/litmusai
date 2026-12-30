"""No command accepts a ruleset with a rule that cannot be evaluated."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app
from litmusai.rulesets import resolve_ruleset

BROKEN_RULE = "rule_f_workplace_emotion"


def _write_ruleset(path: Path, expression: str | None) -> Path:
    data: dict[str, Any] = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
    data["ruleset_version"] = "local-test"
    if expression is not None:
        rule = next(r for r in data["rules"] if r["id"] == BROKEN_RULE)
        rule["expression"] = expression
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture
def broken(tmp_path: Path) -> Path:
    return _write_ruleset(tmp_path / "broken.json", "system.outputs.emotion_inferences ==")


@pytest.fixture
def custom(tmp_path: Path) -> Path:
    return _write_ruleset(tmp_path / "custom.json", None)


@pytest.fixture
def red() -> Path:
    return Path(__file__).parents[1] / "fixtures" / "portfolio" / "workplace_emotion_red.yaml"


def _assert_names_rule(*args: object) -> None:
    result = CliRunner().invoke(app, [str(a) for a in args])
    assert result.exit_code == 2, result.output
    assert result.stdout == ""
    assert f"rule {BROKEN_RULE}: " in result.stderr


def test_ruleset_commands(broken: Path) -> None:
    _assert_names_rule("verify-ruleset", broken)
    _assert_names_rule("ruleset-info", broken)
    _assert_names_rule("diff-ruleset", DEFAULT_RULESET_PATH, broken)


def test_use_ruleset_keeps_the_earlier_selection(broken: Path, custom: Path) -> None:
    _assert_names_rule("use-ruleset", broken)
    assert not list(Path.home().rglob("*.json"))
    assert CliRunner().invoke(app, ["use-ruleset", str(custom)]).exit_code == 0
    _assert_names_rule("use-ruleset", broken)
    assert resolve_ruleset().path == custom.resolve()


def test_a_saved_ruleset_broken_later_is_named(broken: Path, custom: Path) -> None:
    CliRunner().invoke(app, ["use-ruleset", str(custom)])
    custom.write_bytes(broken.read_bytes())
    _assert_names_rule("ruleset-info")


def test_screen_leaves_the_output_file_alone(broken: Path, red: Path, tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    _assert_names_rule("screen", red, "--ruleset", broken, "-o", output)
    assert not output.exists()
    output.write_text("earlier")
    _assert_names_rule("screen", red, "--ruleset", broken, "-o", output)
    assert output.read_text() == "earlier"


def test_portfolio_stops_before_the_first_file(broken: Path, red: Path, tmp_path: Path) -> None:
    output = tmp_path / "portfolio.json"
    _assert_names_rule("portfolio", red.parent, "--ruleset", broken, "-o", output)
    assert not output.exists()


def test_valid_custom_ruleset_still_works(custom: Path, red: Path, tmp_path: Path) -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["verify-ruleset", str(custom)]).exit_code == 0
    output = tmp_path / "report.json"
    result = runner.invoke(app, ["screen", str(red), "--ruleset", str(custom), "-o", str(output)])
    assert result.exit_code == 1
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["categories"]["5.1.f"]["verdict"] == "red"
    assert report["categories"]["5.1.c"]["verdict"] == "clear"
