"""litmus portfolio: every file is accounted for, and a failure is never silent."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from litmusai.cli.main import app
from litmusai.engine.screener import Screener
from litmusai.errors import RuleEvaluationError
from litmusai.models import PortfolioReport

Declare = Callable[..., Path]

RED = {"outputs.emotion_inferences": True, "deployment_context.workplace": True}
AMBER = {"outputs.individual_scores": True}
MALFORMED = "name: [unclosed\n"


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "systems"
    path.mkdir()
    return path


@pytest.fixture
def run(folder: Path, tmp_path: Path) -> Callable[..., tuple[Result, dict[str, Any]]]:
    def portfolio(*args: object) -> tuple[Result, dict[str, Any]]:
        output = tmp_path / "p.json"
        result = litmus("portfolio", folder, "-o", output, *args)
        data = json.loads(output.read_text(encoding="utf-8"))
        PortfolioReport.model_validate(data)
        return result, data

    return portfolio


def test_red_clear_and_malformed(folder: Path, declare: Declare, run: Any) -> None:
    declare("systems/red.yaml", RED)
    declare("systems/clear.yaml")
    (folder / "malformed.yaml").write_text(MALFORMED)
    result, data = run()
    assert result.exit_code == 2
    assert [(f["path"], f["status"]) for f in data["files"]] == [
        ("clear.yaml", "screened"),
        ("malformed.yaml", "error"),
        ("red.yaml", "screened"),
    ]
    assert data["counts"] == {
        "total": 3, "screened": 2, "errors": 1, "red": 1, "amber": 0, "clear": 1,
        "complete": 2, "incomplete": 0,
    }  # fmt: skip
    clear, malformed, red = data["files"]
    assert "report" not in malformed
    assert malformed["error"]["message"].startswith("not valid YAML: ")
    assert malformed["error"]["fix"] == "correct the file."
    for entry in (clear, red):
        assert "error" not in entry
        assert entry["report"]["report_version"] == "1.3"
        assert entry["report"]["summary"]["screening_status"] == "complete"
    assert red["report"]["categories"]["5.1.f"]["declaration_line"] > 1
    assert data["ruleset"] == red["report"]["ruleset_provenance"]
    assert data["ruleset"]["source"] == "bundled"

    lines = result.stdout.splitlines()
    assert "Files: 3. Complete: 2. Incomplete: 0. Failed: 1." in lines
    assert "Red: 1. Amber: 0. Clear and complete: 1. Clear but incomplete: 0." in lines
    for name in ("clear.yaml", "malformed.yaml", "red.yaml"):
        assert sum(name in line for line in lines) == 1
    assert result.stderr.splitlines() == [
        f"Error in folder {folder}: 1 of 3 files could not be screened. "
        "Fix: correct the files listed below, then run again.",
        f"  malformed.yaml: {malformed['error']['message']}",
    ]


def test_only_malformed(folder: Path, run: Any) -> None:
    (folder / "bad.yaml").write_text(MALFORMED)
    result, data = run()
    assert result.exit_code == 2
    assert [f["path"] for f in data["files"]] == ["bad.yaml"]
    assert "FAILED" in result.stdout
    assert "  bad.yaml: not valid YAML: " in result.stderr
    without_output = litmus("portfolio", folder)
    assert without_output.exit_code == 2
    assert "bad.yaml" in without_output.stderr


def test_zero_whatever_the_verdicts_and_statuses(declare: Declare, folder: Path, run: Any) -> None:
    declare("systems/a.yaml", RED)
    declare("systems/b.yaml", AMBER)
    declare("systems/c.yaml", {"influence": None})
    declare("systems/d.yaml", RED | {"influence": None})
    result, data = run()
    assert result.exit_code == 0
    assert result.stderr == ""
    counts = data["counts"]
    assert (counts["complete"], counts["incomplete"]) == (2, 2)
    statuses = [f["report"]["summary"]["screening_status"] for f in data["files"]]
    assert statuses == ["complete", "complete", "incomplete", "incomplete"]
    lines = result.stdout.splitlines()
    assert "Red: 2. Amber: 1. Clear and complete: 0. Clear but incomplete: 1." in lines
    assert "Files: 4. Complete: 2. Incomplete: 2. Failed: 0." in lines


def test_what_is_not_a_declaration_is_an_error(folder: Path, declare: Declare, run: Any) -> None:
    good = declare("systems/z.yaml")
    text = good.read_text(encoding="utf-8")
    contents: dict[str, bytes] = {
        "ci.yml": b"on: push\njobs: {}\n",
        "comment.yaml": b"# nothing\n",
        "empty.yaml": b"",
        "latin.yaml": "name: caf\u00e9".encode("cp1252"),
        "list.yaml": b"- a\n- b\n",
        "merge.yaml": f"{text}<<: {{outputs: {{}}}}\n".encode(),
        "repeat.yaml": f"{text}outputs: {{}}\n".encode(),
    }
    for name, content in contents.items():
        (folder / name).write_bytes(content)
    result, data = run()
    assert result.exit_code == 2
    assert [f["path"] for f in data["files"] if f["status"] == "error"] == list(contents)
    assert data["counts"]["screened"] == 1
    assert all(f["error"]["message"] for f in data["files"] if f["status"] == "error")
    assert str(folder) not in json.dumps([f.get("error") for f in data["files"]])


def test_letter_case_order_and_subfolders(folder: Path, declare: Declare, run: Any) -> None:
    (folder / "sub").mkdir()
    (folder / "x.yaml").mkdir()
    for name in ("b.Yml", "A.YAML", "c.yaml", "sub/red.yaml", "notes.txt", ".yaml"):
        declare(f"systems/{name}")
    result, data = run()
    assert result.exit_code == 0
    assert sorted(f["path"] for f in data["files"]) == [".yaml", "A.YAML", "b.Yml", "c.yaml"]
    paths = [f["path"] for f in data["files"]]
    assert paths.index("b.Yml") < paths.index("c.yaml"), "by name, not .yaml before .yml"


@pytest.mark.skipif(sys.platform == "win32", reason="links need a privilege on Windows")
def test_a_link_to_a_file_that_is_gone_is_an_error(folder: Path, run: Any) -> None:
    (folder / "gone.yaml").symlink_to(folder / "nowhere")
    result, data = run()
    assert result.exit_code == 2
    assert data["files"][0]["error"]["message"] == "file not found"


def test_a_rule_that_fails_on_one_file(
    declare: Declare, folder: Path, run: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare("systems/a.yaml", {"name": "Breaks"})
    declare("systems/b.yaml")
    original = Screener.screen

    def screen(self: Screener, system: Any, **options: Any) -> Any:
        if system.name == "Breaks":
            raise RuleEvaluationError("rule_x", "no such field")
        return original(self, system, **options)

    monkeypatch.setattr(Screener, "screen", screen)
    result, data = run()
    assert result.exit_code == 2
    failed, screened = data["files"]
    assert failed["error"]["message"] == (
        "in rule rule_x: the expression cannot be evaluated: no such field"
    )
    assert screened["status"] == "screened"


class TestNoReportWritten:
    def test_errors_before_the_first_file(self, folder: Path, tmp_path: Path) -> None:
        output, broken = tmp_path / "p.json", tmp_path / "broken.json"
        broken.write_text("{}")
        for args in (
            [folder],
            [tmp_path / "gone"],
            [broken],
            [folder, "--ruleset", broken],
        ):
            result = litmus("portfolio", *args, "-o", output)
            assert result.exit_code == 2
            assert result.stdout == ""
            assert result.stderr.splitlines()[-1] == "No report was written."
            assert not output.exists()
        output.write_text("earlier")
        result = litmus("portfolio", folder, "-o", output)
        assert result.stderr.splitlines()[-1] == (
            f"No report was written. The file at {output} is not from this run."
        )
        assert output.read_text() == "earlier"
        assert "No report" not in litmus("portfolio", folder).stderr

    def test_options_and_output_path(self, declare: Declare, folder: Path, tmp_path: Path) -> None:
        declare("systems/a.yaml")
        refused = litmus("portfolio", folder, "-o", tmp_path / "p.json", "--fail-on", "red")
        assert refused.exit_code == 2, "portfolio has no threshold"
        assert "No report was written." in refused.stderr
        unwritable = litmus("portfolio", folder, "-o", tmp_path / "no" / "p.json")
        assert unwritable.exit_code == 2
        assert unwritable.stderr.splitlines()[-1] == "No report was written."

    def test_no_note_when_the_report_is_there(self, folder: Path, run: Any) -> None:
        (folder / "bad.yaml").write_text(MALFORMED)
        result, _ = run()
        assert "Portfolio report written to " in result.stdout
        assert "No report" not in result.stderr


# Rich keeps one column free on some Windows consoles.
_NARROWEST = "49" if sys.platform == "win32" else "48"


@pytest.mark.parametrize("columns", ["2", "20", "40", "47", _NARROWEST, "60", "80", "120"])
def test_width(columns: str, folder: Path, declare: Declare) -> None:
    """A status or a verdict is never cut off."""
    declare("systems/open.yaml", {"influence": None, "name": "N" * 40})
    (folder / "bad.yaml").write_text(MALFORMED)
    result = subprocess.run(
        [sys.executable, "-m", "litmusai", "portfolio", str(folder)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        env=os.environ | {"PYTHONIOENCODING": "utf-8", "COLUMNS": columns, "NO_COLOR": "1"},
    )
    assert result.returncode == 2
    lines = result.stdout.splitlines()
    if int(columns) < 48:
        assert "open.yaml: INCOMPLETE, CLEAR (not a pass)" in lines
        assert any(line.startswith("bad.yaml: FAILED, not valid YAML") for line in lines)
        return
    assert "FAILED" in result.stdout
    assert ("N" * 40 in result.stdout) == (int(columns) >= 80), "a whole system name"
    start = next(i for i, line in enumerate(lines) if "INCOMPLETE" in line)
    end = next(i for i, line in enumerate(lines) if i > start and line[:1] in "\u251c\u2514")
    cell = [line.split("\u2502")[4].strip() for line in lines[start:end]]
    assert " ".join(cell).split() == ["CLEAR", "(not", "a", "pass)"]
    assert "CLEAR" in lines[start]


def test_help() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "litmusai", "portfolio", "--help"],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        env=os.environ | {"PYTHONIOENCODING": "utf-8", "COLUMNS": "200"},
    )
    text = " ".join(result.stdout.split())
    assert "Does not go into subfolders." in text
    assert (
        "litmus portfolio is a report, not a gate. It exits 0 when every file was processed, "
        "whatever the verdicts, so read each file's status and verdict."
    ) in text
    assert "--fail-on" not in text
