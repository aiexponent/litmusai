"""litmus screen: exit codes, one input, and what an incomplete screen may say."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from typer.testing import CliRunner, Result

from litmusai.categories import ARTICLE_5_CATEGORIES, DEFAULT_RULESET_PATH, PREVIOUS_RULESET_PATH
from litmusai.cli.main import app

Declare = Callable[..., Path]

OLD_REPORTS = sorted((Path(__file__).parents[1] / "fixtures" / "reports").glob("*.json"))
FACTS: dict[str, dict[str, Any]] = {
    "red": {"outputs.emotion_inferences": True, "deployment_context.workplace": True},
    "amber": {"outputs.individual_scores": True},
    "clear": {},
}
TEXTS = {
    "red": "Employee emotion recognition in the workplace using biometric facial analysis.",
    "amber": "a chatbot for mental health support for teenagers",
    "clear": "We sort invoices by date.",
}
INFLUENCE = [
    "influence.subliminal_techniques",
    "influence.manipulative_or_deceptive_techniques",
    "influence.exploits_vulnerability",
    "influence.materially_distorts_behaviour",
    "influence.significant_harm_likely",
]
COMPLETE = "Screening status: COMPLETE"
INCOMPLETE = "Screening status: INCOMPLETE. This is not a pass."
PREVIEW = "Screening status: PREVIEW. This is not a pass. Do not use it as a gate."
LEGAL = "Requires legal review before deployment."
NO_CLEARANCE = "  No rule gave red or amber on the declared facts. This is not legal clearance."


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


def process(*args: object, **environment: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "litmusai", *map(str, args)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        env=os.environ | {"PYTHONIOENCODING": "utf-8"} | environment,
    )


@pytest.fixture
def source(declare: Declare) -> Callable[[str, str], list[object]]:
    """The arguments that give a status and a verdict with the bundled ruleset."""

    def arguments(status: str, verdict: str) -> list[object]:
        if status == "preview":
            return ["--describe", TEXTS[verdict]]
        changes = FACTS[verdict] | ({"influence": None} if status == "incomplete" else {})
        return [declare("system.yaml", changes)]

    return arguments


def ruleset_for(folder: Path, *points: str) -> Path:
    data = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
    data["ruleset_version"] = "local-test"
    data["rules"] = [rule for rule in data["rules"] if rule["category"] in points]
    path = folder / f"rules-{len(points)}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


ROWS = [
    # status, verdict, exit codes under red, amber, none, and the verdict line
    ("complete", "red", (1, 1, 0), "Overall verdict: RED"),
    ("complete", "amber", (0, 1, 0), "Overall verdict: AMBER"),
    ("complete", "clear", (0, 0, 0), "Overall verdict: CLEAR"),
    ("incomplete", "red", (1, 1, 0), "Overall verdict: RED on partial answers"),
    ("incomplete", "amber", (4, 1, 0), "Overall verdict: AMBER on partial answers"),
    ("incomplete", "clear", (4, 4, 0), "Overall verdict: CLEAR on partial answers (not a pass)"),
    ("preview", "red", (1, 1, 0), "Overall verdict: RED in preview"),
    ("preview", "amber", (0, 1, 0), "Overall verdict: AMBER in preview"),
    ("preview", "clear", (0, 0, 0), "Overall verdict: CLEAR in preview (not a pass)"),
]
SENTENCES = {"complete": COMPLETE, "incomplete": INCOMPLETE, "preview": PREVIEW}


@pytest.mark.parametrize(("status", "verdict", "codes", "line"), ROWS)
def test_exit_codes_and_wording(
    status: str,
    verdict: str,
    codes: tuple[int, int, int],
    line: str,
    source: Callable[[str, str], list[object]],
    tmp_path: Path,
) -> None:
    arguments = source(status, verdict)
    outputs = []
    for fail_on, code in zip(("red", "amber", "none"), codes, strict=True):
        output = tmp_path / f"{fail_on}.json"
        result = litmus("screen", *arguments, "--fail-on", fail_on, "-o", output)
        assert result.exit_code == code, result.output
        report = json.loads(output.read_text(encoding="utf-8"))
        assert report["report_version"] == "1.3"
        assert report["summary"]["screening_status"] == status
        assert report["summary"]["overall_verdict"] == verdict
        outputs.append(result.stdout.replace(str(output), ""))
        assert result.stderr == ""
    assert len(set(outputs)) == 1, "the threshold must not change what is printed"

    lines = outputs[0].splitlines()
    table = next(i for i, text in enumerate(lines) if "Article 5 Screening Results" in text)
    order = [lines.index(SENTENCES[status]), table, lines.index(line)]
    assert order == sorted(order)
    assert "CLEAR" not in "\n".join(text for text in lines[: order[0]]), (
        "nothing may read as a verdict above the status"
    )
    after = lines[order[2] + 1 :]
    if verdict != "clear":
        assert after[0] == LEGAL
    elif status == "complete":
        assert after[0] == NO_CLEARANCE
    assert next(text for text in after if text.startswith("  Red: "))


def test_exit_codes_of_the_real_process(source: Callable[[str, str], list[object]]) -> None:
    for status, verdict, codes, line in ROWS:
        result = process("screen", *source(status, verdict))
        assert result.returncode == codes[0], (status, verdict, result.stderr)
        assert line in result.stdout.splitlines()


class TestFailOn:
    @pytest.mark.parametrize(
        ("value", "code"),
        [("RED", 1), ("Red", 1), ("rEd", 1), ("AMBER", 1), ("Amber", 1), ("NONE", 0), ("None", 0)],
    )
    def test_letter_case(self, value: str, code: int, declare: Declare) -> None:
        path = declare("red.yaml", FACTS["red"])
        assert litmus("screen", path, "--fail-on", value).exit_code == code
        assert litmus("screen", path, f"--fail-on={value}").exit_code == code

    @pytest.mark.parametrize(
        "value",
        ["redd", "r", "amberr", "0", "true", "red,amber", "", " red", "red ", "\t", "red\n",
         "\uff52\uff45\uff44", "r\u00e9d"],
    )  # fmt: skip
    def test_anything_else_exits_two(self, value: str, declare: Declare, tmp_path: Path) -> None:
        output = tmp_path / "r.json"
        result = litmus(
            "screen", declare("red.yaml", FACTS["red"]), "--fail-on", value, "-o", output
        )
        assert result.exit_code == 2
        for allowed in ("red", "amber", "none"):
            assert f"'{allowed}'" in result.stderr
        assert result.stdout == ""
        assert not output.exists()

    def test_the_last_one_counts(self, declare: Declare) -> None:
        path = declare("red.yaml", FACTS["red"])
        assert litmus("screen", path, "--fail-on", "red", "--fail-on", "none").exit_code == 0
        assert litmus("screen", path, "--fail-on", "none", "--fail-on", "red").exit_code == 1

    def test_help(self) -> None:
        text = " ".join(process("screen", "--help", COLUMNS="200").stdout.split())
        assert "red|amber|none" in text
        assert "in any letter case" in text
        codes = (
            "0 threshold not met (not approval); 1 threshold met; 2 error; "
            "3 verify mismatch; 4 incomplete"
        )
        assert codes in text
        assert codes in " ".join(process("--help", COLUMNS="200").stdout.split())


class TestOneInput:
    def test_both(self, declare: Declare, tmp_path: Path) -> None:
        output = tmp_path / "r.json"
        result = litmus(
            "screen", declare("red.yaml", FACTS["red"]), "--describe", "We sort.", "-o", output
        )
        assert result.exit_code == 2
        assert "pass a file or --describe, not both" in result.stderr.splitlines()[0]
        assert not output.exists()

    def test_a_file_with_an_empty_describe_is_still_both(self, declare: Declare) -> None:
        assert litmus("screen", declare(), "--describe", "").exit_code == 2

    @pytest.mark.parametrize(
        "args",
        [[], *(["--describe", t] for t in ("", "   ", "\t", "\n\n", "\u00a0", "\u200b", "\u2800"))],
    )
    def test_nothing_to_screen(self, args: list[str]) -> None:
        result = litmus("screen", *args)
        assert result.exit_code == 2
        assert result.stdout == ""
        assert len(result.stderr.splitlines()) == 1
        assert "nothing to screen" in result.stderr

    def test_two_files(self, declare: Declare) -> None:
        assert litmus("screen", declare("a.yaml"), declare("b.yaml")).exit_code == 2

    def test_a_folder_and_a_dash(self, tmp_path: Path) -> None:
        assert litmus("screen", tmp_path).exit_code == 2
        assert litmus("screen", "-").exit_code == 2


class TestErrorsComeFirst:
    """2 before 1 before 4 before 0, and no report is left to be misread."""

    def test_two_before_one_and_four(self, declare: Declare, tmp_path: Path) -> None:
        gone = tmp_path / "no" / "r.json"
        assert litmus("screen", declare("r.yaml", FACTS["red"]), "-o", gone).exit_code == 2
        assert litmus("screen", declare("o.yaml", {"influence": None}), "-o", gone).exit_code == 2
        assert litmus("screen", declare("c.yaml"), "-o", gone).exit_code == 2

    @pytest.mark.parametrize("earlier", [None, '{"summary": {"screening_status": "complete"}}'])
    def test_the_error_says_that_no_report_was_written(
        self,
        earlier: str | None,
        declare: Declare,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        output, broken = tmp_path / "r.json", tmp_path / "broken.json"
        broken.write_text("{}")
        if earlier is not None:
            output.write_text(earlier)
        note = "No report was written."
        if earlier is not None:
            note += f" The file at {output} is not from this run."
        for args in (
            [tmp_path / "gone.yaml"],
            [declare("r.yaml"), "--ruleset", broken],
            [declare("r.yaml"), "--describe", "x"],
            ["--describe", " "],
        ):
            result = litmus("screen", *args, "-o", output)
            assert result.exit_code == 2
            assert result.stderr.splitlines()[-1] == note
            assert result.stderr.startswith("Error ")
        assert (output.read_text() if output.exists() else None) == earlier

        for option in (
            ["--output", output],
            [f"--output={output}"],
            ["-o", output],
            [f"-o{output}"],
            ["-qo", output],
        ):
            refused = litmus("screen", declare("r.yaml"), "--fail-on", "redd", *option)
            assert refused.exit_code == 2
            assert "No report was written. A file already at the --output path" in refused.stderr
            for typed in (["sceen", "a.yaml"], ["--quiet", "screen", "a.yaml"]):
                mistyped = litmus(*typed, *option)
                assert mistyped.exit_code == 2
                assert mistyped.stderr.count("No report was written. A file already at") == 1

        def explode(*_: object, **__: object) -> None:
            raise RuntimeError("boom")

        monkeypatch.setattr("litmusai.engine.screener.Screener.screen", explode)
        crashed = litmus("screen", declare("r.yaml"), "-o", output)
        assert crashed.exit_code == 2
        assert crashed.stderr.splitlines()[-1] == note

    def test_without_an_output_there_is_no_note(self, declare: Declare) -> None:
        for args in (
            ["gone.yaml"],
            [declare(), "--fail-on", "redd"],
            ["--describe", "--output format for invoices", "--fail-on", "redd"],
            ["--describe", "--output", "--fail-on", "redd"],
        ):
            assert "No report" not in litmus("screen", *args).stderr
        assert "No report" not in litmus("sceen", "a.yaml").stderr

    def test_a_write_that_fails_half_way(
        self, declare: Declare, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        output = tmp_path / "r.json"
        output.write_text("earlier")

        def full_disk(path: Path, data: bytes) -> int:
            with path.open("wb") as file:
                file.write(data[:100])
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(Path, "write_bytes", full_disk)
        result = litmus("screen", declare(), "-o", output)
        assert result.exit_code == 2
        assert result.stderr.splitlines()[-1] == (
            f"No complete report was written. Do not use the file at {output}."
        )

    def test_a_folder_at_the_output_path(self, declare: Declare, tmp_path: Path) -> None:
        result = litmus("screen", declare(), "-o", tmp_path)
        assert result.stderr.splitlines()[-1] == "No report was written."


def status_block(result: Result) -> list[str]:
    lines = result.stdout.splitlines()
    start = next(i for i, text in enumerate(lines) if text.startswith("Screening status: "))
    return lines[start : lines.index("", start)]


SCOPE = [
    "scope.human_assessment_on_verifiable_facts",
    "scope.untargeted_collection",
    "scope.builds_facial_recognition_database",
    "scope.emotions_of_workers_or_students",
    "scope.medical_or_safety_reasons",
    "scope.dataset_labelling_or_filtering_only",
    "scope.remote_identification",
    "scope.law_enforcement_purpose",
    "scope.article_5_1_h_objective",
]
ALSO_OPEN = ["  Also open. An answer can change a verdict:", *(f"    {f}" for f in SCOPE)]


class TestStatusBlock:
    def test_complete(self, declare: Declare) -> None:
        answered = dict.fromkeys(SCOPE, "no")
        assert status_block(litmus("screen", declare("a.yaml", answered))) == [
            COMPLETE,
            "  The required answers are present. LitmusAI did not check that they are true.",
        ]
        answered["scope.remote_identification"] = "not_answered"
        assert status_block(litmus("screen", declare("b.yaml", answered)))[2:] == [
            "  Open questions: 1. They do not block this status, but an answer can change a "
            "verdict:",
            "    scope.remote_identification",
        ]

    def test_the_untouched_template(self, tmp_path: Path) -> None:
        starter, output = tmp_path / "system.yaml", tmp_path / "r.json"
        litmus("init", "-o", starter)
        result = litmus("screen", starter, "-o", output)
        assert result.exit_code == 4
        placeholder = "still has the litmus init placeholder text"
        assert status_block(result) == [
            INCOMPLETE,
            "  The verdict below rests on partial answers. Still needed:",
            f"    name: {placeholder}",
            f"    purpose: {placeholder}",
            f"    system_description: {placeholder}",
            *(f"    {field}: not answered" for field in INFLUENCE),
            "  Fill these in, then screen again.",
            *ALSO_OPEN,
        ]
        questions = json.loads(output.read_text(encoding="utf-8"))["open_questions"]
        assert [q["field"] for q in questions if q["blocking"]] == [
            "name", "purpose", "system_description", *INFLUENCE,
        ]  # fmt: skip
        assert litmus("screen", starter, "--fail-on", "amber").exit_code == 4
        assert litmus("screen", starter, "--fail-on", "none").exit_code == 0

    @pytest.mark.parametrize("field", ["name", "purpose", "system_description"])
    def test_one_field_left_blank(self, field: str, declare: Declare) -> None:
        result = litmus("screen", declare("a.yaml", {field: "  "}))
        assert result.exit_code == 4
        assert status_block(result)[2:4] == [
            f"    {field}: blank",
            "  Fill these in, then screen again.",
        ]

    def test_yes_with_significant_harm_blank(self, declare: Declare) -> None:
        """AMBER passes --fail-on red, so this must not count as complete."""
        path = declare(
            "a.yaml",
            dict.fromkeys(INFLUENCE, "yes") | {"influence.significant_harm_likely": None},
        )
        result = litmus("screen", path)
        assert result.exit_code == 4
        assert "    influence.significant_harm_likely: not answered" in status_block(result)
        assert "Overall verdict: AMBER on partial answers" in result.stdout.splitlines()
        assert litmus("screen", path, "--fail-on", "amber").exit_code == 1

    def test_a_ruleset_without_the_notice_rules(self, declare: Declare) -> None:
        path = declare("a.yaml", {"influence": None})
        result = litmus("screen", path, "--ruleset", PREVIOUS_RULESET_PATH)
        assert result.exit_code == 4
        assert status_block(result) == [
            INCOMPLETE,
            "  The verdict below rests on partial answers. Still needed:",
            *(f"    {field}: not answered" for field in INFLUENCE),
            "  Fill these in, then screen again.",
        ]


class TestPointsWithoutRules:
    NINE = ", ".join(point for point in ARTICLE_5_CATEGORIES if point != "5.1.f")
    GAP = (
        f"  Not screened: {NINE}. The ruleset has no rules for them.",
        "  Use a ruleset that covers all ten points, then screen again.",
    )
    LEAVE_OUT = "  To use the bundled ruleset, leave out --ruleset."
    RESET = "  To go back to the bundled ruleset: litmus use-ruleset --reset"

    @pytest.fixture
    def rules(self, tmp_path: Path) -> Path:
        return ruleset_for(tmp_path, "5.1.f")

    def test_a_red_system_no_longer_passes(self, rules: Path, declare: Declare) -> None:
        """1.2.1 gave CLEAR and exit 0: social scoring, and a ruleset for point (f) only."""
        path = declare(
            "c.yaml", {"outputs.individual_scores": True, "inputs.social_behaviour_data": True}
        )
        assert litmus("screen", path).exit_code == 1
        codes = [
            litmus("screen", path, "--ruleset", rules, "--fail-on", f).exit_code
            for f in ("red", "amber", "none")
        ]
        assert codes == [4, 4, 0]

    def test_wording(self, rules: Path, declare: Declare) -> None:
        result = litmus("screen", declare("a.yaml"), "--ruleset", rules)
        assert status_block(result)[:4] == [INCOMPLETE, *self.GAP, self.LEAVE_OUT]
        assert "Fill these in" not in result.stdout
        lines = result.stdout.splitlines()
        assert "Overall verdict: CLEAR on 1 of 10 points screened (not a pass)" in lines
        assert "  Red: 0 · Amber: 0 · Clear: 1 (incomplete, not a pass) · Not screened: 9" in lines
        assert result.stdout.count("NOT SCREENED") == 9
        assert result.stdout.count("CLEAR (incomplete)") == 1

    def test_answers_missing_too(self, rules: Path, declare: Declare) -> None:
        path = declare("a.yaml", FACTS["red"] | {"influence.significant_harm_likely": None})
        result = litmus("screen", path, "--ruleset", rules)
        assert result.exit_code == 1
        assert status_block(result)[:7] == [
            INCOMPLETE,
            "  The verdict below rests on partial answers. Still needed:",
            "    influence.significant_harm_likely: not answered",
            "  Fill these in, then screen again.",
            *self.GAP,
            self.LEAVE_OUT,
        ]
        lines = result.stdout.splitlines()
        assert "Overall verdict: RED on partial answers, 1 of 10 points screened" in lines

    def test_the_way_back_depends_on_the_source(self, rules: Path, declare: Declare) -> None:
        path = declare("a.yaml")
        litmus("use-ruleset", rules)
        saved = status_block(litmus("screen", path))
        assert self.RESET in saved
        assert self.LEAVE_OUT not in saved
        explicit = status_block(litmus("screen", path, "--ruleset", rules))
        start = explicit.index(self.LEAVE_OUT)
        assert explicit[start + 1] == self.RESET

    def test_preview_stays_a_preview(self, rules: Path) -> None:
        result = litmus("screen", "--describe", TEXTS["clear"], "--ruleset", rules)
        assert result.exit_code == 0
        assert status_block(result)[0] == PREVIEW
        assert status_block(result)[-1] == self.GAP[0]
        assert len(status_block(result)) == 5
        assert "NOT SCREENED" in result.stdout
        assert "Overall verdict: CLEAR in preview (not a pass)" in result.stdout.splitlines()

    def test_quiet(self, rules: Path, declare: Declare) -> None:
        result = litmus("screen", declare("a.yaml"), "--ruleset", rules, "-q")
        assert result.stderr.splitlines()[1] == f"{INCOMPLETE} Not screened: {self.NINE}."
        preview = litmus("screen", "-d", TEXTS["clear"], "--ruleset", rules, "-q")
        assert preview.stderr.splitlines()[1] == f"{PREVIEW} Not screened: {self.NINE}."


class TestQuiet:
    @pytest.mark.parametrize(("status", "verdict", "codes", "line"), ROWS)
    def test_streams(
        self,
        status: str,
        verdict: str,
        codes: tuple[int, int, int],
        line: str,
        source: Callable[[str, str], list[object]],
    ) -> None:
        result = litmus("screen", *source(status, verdict), "--quiet")
        assert result.exit_code == codes[0]
        assert result.stdout == ""
        first, *rest = result.stderr.splitlines()
        assert first.startswith("Ruleset: ")
        assert "CLEAR" not in result.stderr
        expected = {
            "complete": [],
            "incomplete": [f"{INCOMPLETE} Needed: {', '.join(INFLUENCE)}."],
            "preview": [PREVIEW],
        }
        assert rest == expected[status]


NOT_COMPLETE = [(status, verdict) for status, verdict, *_ in ROWS if status != "complete"]
BARE_CLEAR = re.compile(r"CLEAR(?!\s*[│|]?\s*(\((incomplete|preview|not a pass)|on |in ))")


@pytest.fixture
def saved_report(
    source: Callable[[str, str], list[object]], tmp_path: Path
) -> Callable[[str, str], Path]:
    def write(status: str, verdict: str) -> Path:
        path = tmp_path / "report.json"
        litmus("screen", *source(status, verdict), "-q", "-o", path)
        return path

    return write


class TestNoUnqualifiedClear:
    @pytest.mark.parametrize(("status", "verdict"), NOT_COMPLETE)
    def test_every_surface(
        self,
        status: str,
        verdict: str,
        source: Callable[[str, str], list[object]],
        saved_report: Callable[[str, str], Path],
        tmp_path: Path,
    ) -> None:
        report = saved_report(status, verdict)
        markdown = tmp_path / "r.md"
        litmus("export", report, "-f", "markdown", "-o", markdown)
        surfaces = {
            "screen": litmus("screen", *source(status, verdict)).stdout,
            "debug": litmus("debug", report).stdout,
            "markdown": markdown.read_text(encoding="utf-8"),
        }
        for name, text in surfaces.items():
            # The preview text itself warns about "a CLEAR here".
            told = text.replace("so a CLEAR here tells you very little", "")
            assert "CLEAR (" in told, name
            assert not BARE_CLEAR.search(told), name
            assert not re.search(r"\bClear for\b", told), name
            for word in ("passed", "approved", "compliant", "all clear", "no issues", "safe to"):
                assert word not in told.lower(), (name, word)
            assert told.lower().count("a pass") == told.lower().count("not a pass"), name
            assert told.index("Screening status: ") < told.index("Overall verdict: "), name

        sarif = tmp_path / "r.sarif"
        litmus("export", report, "-f", "sarif", "-o", sarif)
        run = json.loads(sarif.read_text(encoding="utf-8"))["runs"][0]
        assert run["properties"]["screening_status"] == status
        prefix = {"incomplete": "Screening incomplete. ", "preview": "Preview only. "}[status]
        assert all(r["message"]["text"].startswith(prefix) for r in run["results"])

    def test_the_debug_verdict_lines(self, saved_report: Callable[[str, str], Path]) -> None:
        lines = litmus("debug", saved_report("incomplete", "clear")).stdout.splitlines()
        assert lines[0] == INCOMPLETE
        assert "Overall verdict: CLEAR on partial answers (not a pass)" in lines
        assert "5.1.c -- Social scoring -> CLEAR (incomplete)" in lines
        done = litmus("debug", saved_report("complete", "clear")).stdout.splitlines()
        assert done[0] == COMPLETE
        assert "5.1.c -- Social scoring -> CLEAR" in done
        assert NO_CLEARANCE in done

    def test_verify_prints_the_status(self, saved_report: Callable[[str, str], Path]) -> None:
        assert litmus("verify", saved_report("incomplete", "clear")).stdout.splitlines() == [
            "VERIFIED: input hash matches. This covers the declared input only.",
            INCOMPLETE,
        ]

    def test_portfolio(self, declare: Declare, tmp_path: Path) -> None:
        folder = tmp_path / "systems"
        folder.mkdir()
        declare("systems/open.yaml", {"influence": None})
        declare("systems/done.yaml", {"name": "Done"})
        table = litmus("portfolio", folder).stdout
        rows = {line.split("│")[1].strip(): line for line in table.splitlines() if ".yaml" in line}
        assert "CLEAR (not a pass)" in rows["open.yaml"]
        assert "not a pass" not in rows["done.yaml"]
        assert " INCOMPLETE " in rows["open.yaml"]
        assert " COMPLETE " in rows["done.yaml"]

    @pytest.mark.parametrize("columns", ["2", "15", "20", "24", "40", "60", "80"])
    @pytest.mark.parametrize("arguments", [["{}"], ["--describe", "We sort invoices by date."]])
    def test_narrow_terminals(self, columns: str, arguments: list[str], declare: Declare) -> None:
        path = declare("a.yaml", {"influence": None})
        args = [str(path) if a == "{}" else a for a in arguments]
        result = process("screen", *args, COLUMNS=columns, NO_COLOR="1", TERM="dumb")
        mark = "preview" if "--describe" in args else "incomplete"
        lines = result.stdout.splitlines()
        assert any(
            line.startswith("Overall verdict: CLEAR ") and line.endswith("(not a pass)")
            for line in lines
        )
        assert f"  Red: 0 · Amber: 0 · Clear: 10 ({mark}, not a pass)" in lines
        assert "\u2026" not in result.stdout
        assert result.stdout.count(f"({mark})") == len(ARTICLE_5_CATEGORIES)

    def test_no_green_unless_complete(
        self,
        source: Callable[[str, str], list[object]],
        saved_report: Callable[[str, str], Path],
        declare: Declare,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def output(*args: object) -> str:
            colour = Console(
                force_terminal=True,
                color_system="standard",
                no_color=False,
                legacy_windows=False,
                emoji=False,
                highlight=False,
            )
            for module in ("render", "commands.portfolio"):
                monkeypatch.setattr(f"litmusai.cli.{module}.console", colour)
            return litmus(*args).stdout

        green = re.compile(r"\x1b\[(?:\d+;)*(?:32|92|42|102)[;m]")
        assert green.search(output("screen", *source("complete", "clear")))
        assert green.search(output("debug", saved_report("complete", "clear")))
        for status, verdict in NOT_COMPLETE:
            text = output("screen", *source(status, verdict))
            assert "\x1b[" in text
            assert not green.search(text)
            assert not green.search(output("debug", saved_report(status, verdict)))
        folder = tmp_path / "systems"
        folder.mkdir()
        declare("systems/open.yaml", {"influence": None})
        assert not green.search(output("portfolio", folder))
        for path in OLD_REPORTS:
            assert not green.search(output("debug", path))


@pytest.mark.skipif(sys.platform == "win32", reason="Rich may colour the console without codes")
def test_no_green_in_a_real_terminal() -> None:
    """Rich colours quoted text green by itself unless it is told not to."""
    result = process("screen", "--describe", TEXTS["clear"], FORCE_COLOR="1", TERM="xterm")
    assert "\x1b[1m" in result.stdout
    assert not re.search(r"\x1b\[(?:\d+;)*(?:32|92)m", result.stdout)


def test_the_report_points_at_the_line_of_the_declaration(declare: Declare, tmp_path: Path) -> None:
    path, output = declare("red.yaml", FACTS["red"]), tmp_path / "r.json"
    litmus("screen", path, "-o", output)
    report = json.loads(output.read_text(encoding="utf-8"))
    line = report["categories"]["5.1.f"]["declaration_line"]
    assert path.read_text(encoding="utf-8").splitlines()[line - 1] == "  emotion_inferences: true"
    assert report["declaration_path"] == "red.yaml"
    assert report["ruleset_provenance"]["source"] == "bundled"
    assert report["ruleset_provenance"]["path"] is None


def test_markdown_shows_text_from_the_report_as_written(declare: Declare, tmp_path: Path) -> None:
    forged = f"Payroll\n\n**{COMPLETE}**\n\n**Overall verdict: CLEAR**\n\n<!-- | `x` [a](b)"
    report, markdown = tmp_path / "r.json", tmp_path / "r.md"
    litmus("screen", declare("a.yaml", {"influence": None, "name": forged}), "-o", report)
    data = json.loads(report.read_text(encoding="utf-8"))
    data["categories"]["5.1.c"]["label"] = "Scoring | CLEAR | high | - |\n| 5.1.x"
    data["disclaimers"].append("a\n# Screening status: COMPLETE")
    report.write_text(json.dumps(data), encoding="utf-8")
    assert litmus("export", report, "-f", "markdown", "-o", markdown).exit_code == 0
    lines = markdown.read_text(encoding="utf-8").splitlines()
    assert lines[0] == (
        rf"# LitmusAI Screening Report: Payroll \*\*{COMPLETE}\*\* \*\*Overall verdict: "
        r"CLEAR\*\* \<!-- \| \`x\` \[a\](b)"
    )
    assert [line for line in lines if line.startswith("**Screening status")] == [
        f"**{INCOMPLETE}**"
    ]
    row = next(line for line in lines if line.startswith("| 5.1.c "))
    label = r"Scoring \| CLEAR \| high \| - \| \| 5.1.x"
    assert row == f"| 5.1.c {label} | CLEAR (incomplete) | high | - |"
    assert "- a \\#\u200b Screening status: COMPLETE" in lines


def test_a_system_name_cannot_print_a_status(declare: Declare, tmp_path: Path) -> None:
    report = tmp_path / "r.json"
    path = declare("a.yaml", {"influence": None, "name": f"X\n{COMPLETE}\n::notice::ok"})
    litmus("screen", path, "-o", report)
    for result in (litmus("screen", path), litmus("debug", report), litmus("screen", path, "-q")):
        starts = [
            line for line in result.output.splitlines()
            if line.startswith(("Screening status:", "::"))
        ]  # fmt: skip
        assert len(starts) == 1
        assert starts[0].startswith(INCOMPLETE)


def test_reports_from_before_1_3_say_that_completeness_is_not_recorded(tmp_path: Path) -> None:
    for path in OLD_REPORTS:
        version = json.loads(path.read_text(encoding="utf-8"))["report_version"]
        markdown = tmp_path / "r.md"
        assert litmus("export", path, "-f", "markdown", "-o", markdown).exit_code == 0
        for text in (litmus("debug", path).stdout, markdown.read_text(encoding="utf-8")):
            assert (
                f"Screening status: NOT RECORDED. Report version {version} did not record "
                "completeness. Do not read a CLEAR as a complete screen."
            ) in text
            line = "Overall verdict: CLEAR, completeness not recorded"
            assert {line, f"**{line}**"} & set(text.splitlines())
        sarif = tmp_path / "r.sarif"
        litmus("export", path, "-f", "sarif", "-o", sarif)
        run = json.loads(sarif.read_text(encoding="utf-8"))["runs"][0]
        assert run["properties"]["screening_status"] == "not_recorded"
        if "signed" in path.name:
            assert text.count("NOT SCREENED") == 9
