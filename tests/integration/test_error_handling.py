"""Every failure a user can cause is one line on stderr with a fix, and exit code 2."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest
import typer.main
from typer.testing import CliRunner

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app

DECLARATION = """\
name: Invoice sorter
version: "1.0"
provider: Example GmbH
purpose: Sorts invoices by date.
system_description: Reads invoice dates and sorts the files.
deployment_jurisdictions: [EU]
output_consumed_in_eu: true
subject_population:
  categories: [workers]
"""


def run(*args: object) -> tuple[int, str, str]:
    result = CliRunner().invoke(app, [str(a) for a in args])
    return result.exit_code, result.stdout, result.stderr


def assert_clean_error(outcome: tuple[int, str, str], *expected: str) -> None:
    code, stdout, stderr = outcome
    assert code == 2, stderr
    assert stdout == ""
    first = stderr.splitlines()[0]
    assert first.startswith("Error ")
    assert " Fix: " in first
    for text in expected:
        assert text in stderr
    assert "Traceback" not in stderr
    assert "pydantic.dev" not in stderr


@pytest.fixture
def declaration(tmp_path: Path) -> Path:
    path = tmp_path / "invoices.yaml"
    path.write_text(DECLARATION, encoding="utf-8")
    return path


@pytest.fixture
def report(declaration: Path, tmp_path: Path) -> Path:
    path = tmp_path / "report.json"
    assert run("screen", declaration, "-o", path, "--fail-on", "none")[0] == 0
    return path


Command = Callable[[Path], list[object]]

READS_JSON: dict[str, Command] = {
    "export": lambda p: ["export", p, "-o", p.parent / "never.md", "-f", "markdown"],
    "verify": lambda p: ["verify", p],
    "debug": lambda p: ["debug", p],
    "use-ruleset": lambda p: ["use-ruleset", p],
    "verify-ruleset": lambda p: ["verify-ruleset", p],
    "ruleset-info": lambda p: ["ruleset-info", p],
    "diff-ruleset": lambda p: ["diff-ruleset", DEFAULT_RULESET_PATH, p],
    "screen --ruleset": lambda p: ["screen", "--describe", "sorts invoices", "--ruleset", p],
    "portfolio --ruleset": lambda p: ["portfolio", p.parent, "--ruleset", p],
}


@pytest.mark.parametrize("command", READS_JSON.values(), ids=READS_JSON.keys())
class TestJsonInputs:
    def test_missing(self, command: Command, tmp_path: Path) -> None:
        assert_clean_error(run(*command(tmp_path / "gone.json")), "gone.json", "not found")

    def test_unreadable(self, command: Command, tmp_path: Path) -> None:
        folder = tmp_path / "folder.json"
        folder.mkdir()
        assert_clean_error(run(*command(folder)), "folder.json")

    def test_not_json(self, command: Command, tmp_path: Path) -> None:
        path = tmp_path / "bad.json"
        path.write_text('{"a": ')
        assert_clean_error(run(*command(path)), "bad.json", "not valid JSON", "line 1")

    def test_not_an_object(self, command: Command, tmp_path: Path) -> None:
        path = tmp_path / "list.json"
        path.write_text("[]")
        assert_clean_error(run(*command(path)), "list.json", "JSON object")

    def test_not_utf8(self, command: Command, tmp_path: Path) -> None:
        path = tmp_path / "latin.json"
        path.write_bytes(b'{"a": "\xe9"}')
        assert_clean_error(run(*command(path)), "latin.json", "UTF-8")


@pytest.mark.parametrize(
    "command",
    ["use-ruleset", "verify-ruleset", "ruleset-info", "diff-ruleset", "screen --ruleset"],
)
def test_empty_ruleset_lists_each_missing_field(command: str, tmp_path: Path) -> None:
    path = tmp_path / "empty.json"
    path.write_text("{}")
    outcome = run(*READS_JSON[command](path))
    assert_clean_error(outcome, "empty.json", "\n  ruleset_version: ", "\n  rules: ")


class TestDeclarations:
    @pytest.mark.parametrize("command", ["screen", "verify"])
    @pytest.mark.parametrize(
        ("content", "expected"),
        [
            (b"name: [unclosed\n", "not valid YAML"),
            (b"name: \xff\xfe\n", "UTF-8"),
            (b"", "does not hold a declaration"),
            (b"- a\n- b\n", "does not hold a declaration"),
            (b"name: only a name\n", "\n  purpose: "),
            (DECLARATION.encode() + b"colour: blue\n", "\n  colour: "),
            (DECLARATION.encode() + b"metadata: {last_reviewed: 2026-02-30}\n", "day"),
            (DECLARATION.encode() + b"mitigations: !!int ''\n", "not valid YAML"),
        ],
    )
    def test_bad_file(
        self, command: str, content: bytes, expected: str, tmp_path: Path, report: Path
    ) -> None:
        path = tmp_path / "bad.yaml"
        path.write_bytes(content)
        args = ["screen", path] if command == "screen" else ["verify", report, path]
        assert_clean_error(run(*args), "Error reading", "bad.yaml", expected)

    def test_missing_file(self, tmp_path: Path, report: Path) -> None:
        gone = tmp_path / "gone.yaml"
        assert_clean_error(run("screen", gone), "gone.yaml", "not found")
        assert_clean_error(run("verify", report, gone), "gone.yaml", "not found")

    def test_byte_order_mark_is_accepted(self, tmp_path: Path) -> None:
        path = tmp_path / "bom.yaml"
        path.write_bytes(b"\xef\xbb\xbf" + DECLARATION.encode())
        assert run("screen", path, "--fail-on", "none")[0] == 0
        ruleset = tmp_path / "bom.json"
        ruleset.write_bytes(b"\xef\xbb\xbf" + DEFAULT_RULESET_PATH.read_bytes())
        assert run("verify-ruleset", ruleset)[0] == 0

    def test_a_number_too_large_for_python(self, tmp_path: Path) -> None:
        path = tmp_path / "large.yaml"
        path.write_text(
            DECLARATION + "mitigations: !!timestamp 2001-01-01 00:00:00+9999999999:00\n"
        )
        assert_clean_error(run("screen", path), "Error reading")

    def test_portfolio_takes_either_letter_case(self, tmp_path: Path) -> None:
        (tmp_path / "ONE.YAML").write_text(DECLARATION)
        (tmp_path / "two.Yml").write_text(DECLARATION)
        code, stdout, _ = run("portfolio", tmp_path)
        assert code == 0
        assert stdout.count("Invoice sorter") == 2

    @pytest.mark.parametrize("value", ["!!timestamp x", "!!bool maybe", "!!int ''"])
    def test_python_internals_are_not_shown(self, value: str, tmp_path: Path) -> None:
        path = tmp_path / "tag.yaml"
        path.write_text(DECLARATION + f"mitigations: {value}\n")
        outcome = run("screen", path)
        assert_clean_error(outcome, "a value does not fit the type given for it")

    def test_describe_text_that_is_not_utf8(self) -> None:
        assert_clean_error(run("screen", "--describe", "bad \udcff"), "not valid UTF-8")

    def test_portfolio_shows_what_is_wrong_and_goes_on(self, tmp_path: Path) -> None:
        folder = tmp_path / "systems"
        folder.mkdir()
        (folder / "good.yaml").write_text(DECLARATION)
        (folder / "bad.yaml").write_text(DECLARATION + "colour: blue\nsize: 1\n")
        code, stdout, stderr = run("portfolio", folder)
        flat = " ".join(stdout.replace("\u2502", " ").split())
        assert "colour" in flat
        assert "1 more" in flat
        assert "Invoice" in flat
        assert code == 2
        assert "1 of 2 files could not be screened" in stderr.splitlines()[0]
        assert stderr.splitlines()[1].startswith("  bad.yaml: ")

    @pytest.mark.parametrize("args", [["screen"], ["screen", "--describe", ""]])
    def test_nothing_to_screen(self, args: list[str]) -> None:
        assert_clean_error(run(*args), "nothing to screen")

    def test_portfolio_folder(self, tmp_path: Path) -> None:
        assert_clean_error(run("portfolio", tmp_path / "gone"), "folder not found")
        assert_clean_error(run("portfolio", tmp_path), "no .yaml or .yml files")


def _refuse(*_: object, **__: object) -> None:
    raise PermissionError(13, "Permission denied")


class TestRefusedByTheSystem:
    def test_init(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(Path, "exists", _refuse)
        outcome = run("init", "-o", tmp_path / "x.yaml")
        assert_clean_error(outcome, "Error writing", "permission denied")

    def test_portfolio(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(Path, "iterdir", _refuse)
        assert_clean_error(run("portfolio", tmp_path), "Error reading", "permission denied")

    @pytest.mark.skipif(sys.platform == "win32", reason="POSIX file permissions")
    def test_unreadable_file(self, declaration: Path) -> None:
        declaration.chmod(0)
        if os.access(declaration, os.R_OK):
            pytest.skip("root reads every file")
        assert_clean_error(run("screen", declaration), "Error reading", "permission denied")
        assert_clean_error(run("verify-ruleset", declaration), "permission denied")

    def test_name_too_long(self) -> None:
        assert_clean_error(run("init", "-o", "x" * 5000))
        assert_clean_error(run("portfolio", "x" * 5000))


class TestOutputs:
    @pytest.mark.parametrize("command", ["screen", "export", "init"])
    def test_missing_folder(
        self, command: str, declaration: Path, report: Path, tmp_path: Path
    ) -> None:
        target = tmp_path / "no" / "out.json"
        args: dict[str, list[object]] = {
            "screen": ["screen", declaration, "-o", target],
            "export": ["export", report, "-o", target],
            "init": ["init", "-o", target],
        }
        assert_clean_error(run(*args[command]), str(target), "create the folder")
        assert not target.parent.exists()

    def test_output_is_a_folder(self, declaration: Path, tmp_path: Path) -> None:
        assert_clean_error(run("screen", declaration, "-o", tmp_path), "Error writing")

    def test_init_does_not_overwrite(self, declaration: Path) -> None:
        assert_clean_error(run("init", "-o", declaration), "already exists", "--force")
        assert declaration.read_text(encoding="utf-8") == DECLARATION

    def test_report_is_utf8_with_unix_line_endings(self, report: Path) -> None:
        raw = report.read_bytes()
        assert b"\r\n" not in raw
        json.loads(raw.decode("utf-8"))

    def test_unknown_export_format_is_found_before_the_report_is_read(self, tmp_path: Path) -> None:
        assert_clean_error(
            run("export", tmp_path / "gone.json", "-o", tmp_path / "x", "-f", "xyz"),
            "Unknown format: 'xyz'",
        )

    def test_unknown_diff_format(self) -> None:
        assert_clean_error(
            run("diff-ruleset", DEFAULT_RULESET_PATH, DEFAULT_RULESET_PATH, "-f", "yaml"),
            "yaml",
            "human or json",
        )


def test_a_json_file_over_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "large.json"
    path.write_text(" " * 10_000_001)
    outcome = run("verify-ruleset", path)
    assert_clean_error(outcome, "the file is larger than 10 MB", "check that this is the right")
    assert len(outcome[2].splitlines()) == 1


def test_many_keys_and_one_repeated_do_not_take_long(tmp_path: Path) -> None:
    path = tmp_path / "keys.json"
    path.write_text("{" + ",".join(f'"k{i}": 1' for i in range(200_000)) + ', "k199999": 1}')
    started = time.monotonic()
    assert_clean_error(run("verify-ruleset", path), "the key 'k199999' is repeated")
    assert time.monotonic() - started < 10  # counting each key took hours


class TestDebugOption:
    def test_traceback_only_with_debug(self, declaration: Path, tmp_path: Path) -> None:
        args = ["screen", declaration, "-o", tmp_path / "no" / "report.json"]
        plain_run = run(*args)
        debug_run = run("--debug", *args)
        assert_clean_error(plain_run)
        assert debug_run[0] == 2
        assert "Traceback (most recent call last)" in debug_run[2]
        assert plain_run[2] in debug_run[2]
        for line in plain_run[2].splitlines():
            assert debug_run[2].count(line) == 1

    def test_debug_repeats_nothing_from_a_chain_of_errors(self, tmp_path: Path) -> None:
        """A bad ruleset raises one error from another with the same words."""
        output = tmp_path / "r.json"
        args = ["screen", "x.yaml", "--ruleset", tmp_path / "gone.json", "-o", output]
        stderr = run("--debug", *args)[2]
        assert stderr.count("Error reading") == 1
        assert stderr.count("No report was written.") == 1
        assert "\nlitmusai.errors.RulesetError\n" in stderr

    def test_unexpected_error_exits_two_and_points_to_debug(
        self, declaration: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def explode(*_: object, **__: object) -> None:
            raise KeyError("boom\nsecond line")

        monkeypatch.setattr("litmusai.engine.screener.Screener.screen", explode)
        code, stdout, stderr = run("screen", declaration)
        assert code == 2
        assert stdout == ""
        assert len(stderr.splitlines()) == 1
        assert stderr.startswith("Error: unexpected KeyError: ")
        assert "litmus --debug <command>" in stderr
        assert "Traceback" in run("--debug", "screen", declaration)[2]

    def test_debug_does_not_stay_on(self, capsys: pytest.CaptureFixture[str]) -> None:
        command = typer.main.get_command(app)
        for args, shown in ((["--debug", "debug", "gone"], True), (["debug", "gone"], False)):
            with pytest.raises(SystemExit):
                command.main(args)
            assert ("Traceback" in capsys.readouterr().err) is shown

    def test_through_the_real_process(self, tmp_path: Path) -> None:
        command = [sys.executable, "-m", "litmusai", "screen", str(tmp_path / "gone.yaml")]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        assert_clean_error((result.returncode, result.stdout, result.stderr), "not found")
