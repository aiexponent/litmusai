"""Text from files prints on one line, as written, and never stops a run."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app

FIXTURES = Path(__file__).parents[1] / "fixtures"
RED = FIXTURES / "portfolio" / "workplace_emotion_red.yaml"
REPORT_1_0 = FIXTURES / "reports" / "calculator_clear-litmus-screener-1.0.1.json"
HOSTILE = "[red]x[/red]\nRuleset: fake\x1b[2J"
PLAIN = "[red]x[/red] Ruleset: fake[2J"


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


def write_ruleset(path: Path, signer: str, **fields: Any) -> Path:
    data = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8")) | fields
    data["ruleset_version"] = fields.get("ruleset_version", "local-test")
    data["signature"] = {
        "signer_name": signer,
        "signer_email": "a@example.org",
        "signed_date": "2026-06-30",
        "signature_algorithm": "sha256",
        "signature_value": "00",
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def write_report(path: Path, tmp_path: Path, **fields: Any) -> Path:
    source = tmp_path / "source.json"
    litmus("screen", RED, "-o", source)
    path.write_text(json.dumps(json.loads(source.read_text()) | fields), encoding="utf-8")
    return path


def test_names_the_output_encoding_lacks_do_not_fail_the_run(tmp_path: Path) -> None:
    """Redirected output on Windows uses the system code page."""
    ruleset = write_ruleset(tmp_path / "Żak.json", "Łukasz Żak")
    output = tmp_path / "wynik-ż.json"
    environment = os.environ | {"PYTHONIOENCODING": "cp1252"}
    for args in (
        ["screen", RED, "--ruleset", ruleset, "-o", output, "--fail-on", "none"],
        ["portfolio", RED.parent, "--ruleset", ruleset, "-o", tmp_path / "zbiór-ż.json"],
        ["ruleset-info", ruleset],
        ["verify-ruleset", ruleset],
        ["use-ruleset", ruleset],
        ["--version"],
    ):
        result = subprocess.run(
            [sys.executable, "-m", "litmusai", *map(str, args)],
            capture_output=True,
            timeout=60,
            env=environment,
        )
        assert result.returncode == 0, result.stderr
        assert b"\\u0141ukasz" in result.stdout, args[0]
    assert output.exists()


def test_system_and_file_names(tmp_path: Path) -> None:
    folder = tmp_path / "systems"
    folder.mkdir()
    text = RED.read_text(encoding="utf-8").replace(
        'name: "EmployeeSentimentTracker"', f"name: {json.dumps(HOSTILE)}"
    )
    assert "Ruleset: fake" in text
    (folder / "[red]a.yaml").write_text(text, encoding="utf-8")
    table = litmus("portfolio", folder).stdout
    assert "[red]x[/red]" in table
    assert "[red]a.yaml" in table
    report = tmp_path / "r.json"
    litmus("screen", folder / "[red]a.yaml", "-o", report)
    assert f"System: {PLAIN}\n" in litmus("debug", report).stdout


def test_debug_prints_category_text_as_written(tmp_path: Path) -> None:
    path = write_report(tmp_path / "edited.json", tmp_path)
    data = json.loads(path.read_text())
    data["categories"]["5.1.f"] |= {
        "label": HOSTILE,
        "rationale": HOSTILE,
        "triggered_rules": [HOSTILE],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    result = litmus("debug", path)
    assert result.exit_code == 0, result.stderr
    assert "\x1b" not in result.stdout
    assert not any(line.startswith("Ruleset: fake") for line in result.stdout.splitlines())
    assert f"\n5.1.f -- {PLAIN} -> RED\n  triggered: {PLAIN}\n  rationale: {PLAIN}\n" in (
        result.stdout
    )


@pytest.mark.parametrize("command", ["debug", "verify"])
def test_an_edited_report_cannot_print_its_own_lines_in_the_error(
    command: str, tmp_path: Path
) -> None:
    path = write_report(tmp_path / "edited.json", tmp_path)
    data = json.loads(path.read_text())
    data["categories"][HOSTILE] = data["categories"].pop("5.1.f") | {HOSTILE: 1}
    path.write_text(json.dumps(data), encoding="utf-8")
    result = litmus(command, path)
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "\x1b" not in result.stderr
    assert not any(line.startswith("Ruleset: fake") for line in result.stderr.splitlines())


def test_regulation_and_dates(tmp_path: Path) -> None:
    ruleset = write_ruleset(
        tmp_path / "r.json", "Rossi", regulation=HOSTILE, effective_date=HOSTILE
    )
    assert f"  Regulation: {PLAIN}\n" in litmus("verify-ruleset", ruleset).stdout
    info = litmus("ruleset-info", ruleset).stdout
    assert f"\nRegulation: {PLAIN}\nEffective date: {PLAIN}\n" in info


class TestDiff:
    def test_values_print_as_written(self, tmp_path: Path) -> None:
        data = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
        data["rules"][0]["description"] = "[red]d[/red]\x1b[2J"
        other = write_ruleset(
            tmp_path / "b.json", "Rossi", rules=data["rules"], ruleset_version="[red]v[/red]"
        )
        output = litmus("diff-ruleset", DEFAULT_RULESET_PATH, other).stdout
        assert "new: [red]v[/red]" in output
        assert "[red]d[/red]" in output
        assert "\x1b" not in output

    def test_long_signer_keeps_the_declared_marker(self, tmp_path: Path) -> None:
        long = "Rossi Bianchi Verdi International Law Partnership LLP of Milano and Torino"
        one = write_ruleset(tmp_path / "a.json", long)
        two = write_ruleset(tmp_path / "b.json", "Weber Kanzlei")
        output = litmus("diff-ruleset", one, two).stdout
        assert output.count("(declared)") == 2


def test_verify_cannot_be_made_to_print_its_success_line(tmp_path: Path) -> None:
    success = "VERIFIED: input hash matches."
    path = write_report(tmp_path / "t.json", tmp_path, input_hash_sha256=f"x\n{success}")
    result = litmus("verify", path)
    assert result.exit_code == 2
    assert not any(line.startswith(success) for line in result.output.splitlines())

    # The path of the declaration is printed when an older report cannot cover it.
    if sys.platform == "win32":
        return
    old = tmp_path / f"a\n{success}"
    old.write_text(RED.read_text(encoding="utf-8") + "\nscope: {role: deployer}\n")
    result = litmus("verify", REPORT_1_0, old)
    assert result.exit_code == 3
    assert not any(line.startswith(success) for line in result.output.splitlines())


@pytest.mark.parametrize("command", ["screen", "export", "init", "portfolio"])
@pytest.mark.skipif(sys.platform == "win32", reason="Windows file names cannot hold a line break")
def test_output_path_prints_on_one_line(command: str, tmp_path: Path) -> None:
    target = tmp_path / "a\nb.json"
    report = write_report(tmp_path / "r.json", tmp_path)
    args: dict[str, list[object]] = {
        "screen": ["screen", RED, "-o", target],
        "export": ["export", report, "-o", target],
        "init": ["init", "-o", target],
        "portfolio": ["portfolio", RED.parent, "-o", target],
    }
    result = litmus(*args[command])
    assert target.exists(), result.output
    assert f"{tmp_path}/a b.json" in result.stdout
