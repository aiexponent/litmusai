"""litmus export: what it accepts, and what is left behind when it refuses."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app

Declare = Callable[..., Path]
FORMATS = ("json", "markdown", "sarif")
OLD_REPORTS = sorted((Path(__file__).parents[1] / "fixtures" / "reports").glob("*.json"))
WRITTEN_NOTHING = "No report was written."


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


@pytest.fixture
def report(declare: Declare, tmp_path: Path) -> Path:
    """A complete red report of version 1.3."""
    red = {"outputs.emotion_inferences": True, "deployment_context.workplace": True}
    path = tmp_path / "report.json"
    assert litmus("screen", declare("red.yaml", red), "-o", path).exit_code == 1
    return path


NOT_REPORTS: dict[str, str | bytes] = {
    "empty object": "{}",
    "list": "[]",
    "text": '"x"',
    "number": "42",
    "null": "null",
    "other fields": '{"a": 1}',
    "version and nothing else": '{"report_version": "1.3"}',
    "null version": '{"report_version": null}',
    "a later version": '{"report_version": "2.0"}',
    "portfolio": '{"portfolio_version": "1.0", "files": []}',
    "ruleset": DEFAULT_RULESET_PATH.read_bytes(),
    "declaration": '{"name": "A", "version": "1", "provider": "B"}',
    "cut off": '{"report_version": "1.3", "summ',
    "repeated key": '{"report_version": "1.2", "report_version": "1.3"}',
    "empty file": "",
    "binary": b"\x89PNG\x00\xff",
}


@pytest.mark.parametrize("content", NOT_REPORTS.values(), ids=NOT_REPORTS.keys())
@pytest.mark.parametrize("fmt", FORMATS)
def test_what_is_not_a_report_writes_nothing(
    content: str | bytes, fmt: str, tmp_path: Path
) -> None:
    source, output = tmp_path / "in.json", tmp_path / "out"
    source.write_bytes(content.encode() if isinstance(content, str) else content)
    result = litmus("export", source, "-f", fmt, "-o", output)
    assert result.exit_code == 2
    assert result.stdout == ""
    assert not output.exists()
    lines = result.stderr.splitlines()
    assert lines[0].startswith("Error ")
    assert " Fix: " in lines[0]
    assert "unexpected" not in lines[0]
    assert lines[-1] == WRITTEN_NOTHING

    output.write_bytes(b"earlier")
    again = litmus("export", source, "-f", fmt, "-o", output)
    assert again.exit_code == 2
    assert output.read_bytes() == b"earlier"
    assert again.stderr.splitlines()[-1] == (
        f"{WRITTEN_NOTHING} The file at {output} is not from this run."
    )


def test_a_missing_file_and_a_folder(tmp_path: Path) -> None:
    for source in (tmp_path / "gone.json", tmp_path):
        result = litmus("export", source, "-o", tmp_path / "out")
        assert result.exit_code == 2
        assert len(result.stderr.splitlines()) == 2
        assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("fmt", ["pdf", "xyz", ""])
def test_the_format_is_checked_first(fmt: str, report: Path, tmp_path: Path) -> None:
    bad, output = tmp_path / "bad.json", tmp_path / "out"
    bad.write_text("{}")
    for source in (report, bad):
        result = litmus("export", source, "-f", fmt, "-o", output)
        assert result.exit_code == 2
        assert "Supported formats: json, markdown, sarif" in result.stderr
        assert result.stderr.splitlines()[-1] == WRITTEN_NOTHING
        assert not output.exists()


def test_a_refused_option_says_that_nothing_was_written(report: Path, tmp_path: Path) -> None:
    result = litmus("export", report, "-o", tmp_path / "out", "--nope")
    assert result.exit_code == 2
    assert f"{WRITTEN_NOTHING} A file already at the --output path" in result.stderr
    assert WRITTEN_NOTHING not in litmus("export", report).stderr


def test_a_failure_while_converting_leaves_the_output_alone(
    report: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*_: object, **__: object) -> None:
        raise RuntimeError("boom")

    output = tmp_path / "out.md"
    output.write_text("earlier")
    monkeypatch.setattr("litmusai.cli.commands.export.to_markdown", explode)
    result = litmus("export", report, "-f", "markdown", "-o", output)
    assert result.exit_code == 2
    assert output.read_text() == "earlier"
    assert result.stderr.splitlines()[-1].startswith(WRITTEN_NOTHING)


@pytest.mark.parametrize("fmt", FORMATS)
def test_every_version_exports(fmt: str, report: Path, tmp_path: Path) -> None:
    sources = [*OLD_REPORTS, report]
    versions = {json.loads(path.read_text("utf-8"))["report_version"] for path in sources}
    assert versions == {"1.0", "1.1", "1.2", "1.3"}
    for source in sources:
        output = tmp_path / "out"
        result = litmus("export", source, "-f", fmt, "-o", output)
        assert result.exit_code == 0, result.stderr
        assert result.stdout == f"Exported to {output} ({fmt})\n"
        if fmt == "json":
            written: dict[str, Any] = json.loads(output.read_text("utf-8"))
            assert written == json.loads(source.read_text("utf-8"))


def test_exporting_onto_the_input(report: Path) -> None:
    before = json.loads(report.read_text("utf-8"))
    assert litmus("export", report, "-o", report).exit_code == 0
    assert json.loads(report.read_text("utf-8")) == before
