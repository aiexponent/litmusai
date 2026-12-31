"""SARIF export: which results there are, and where they point.

The full SARIF 2.1.0 schema is checked by verification/harness.py, which
downloads it. `SHAPE` holds what that schema and code scanning ask of the parts
written here.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from typer.testing import CliRunner, Result

from litmusai.categories import ARTICLE_5_CATEGORIES, DEFAULT_RULESET_PATH
from litmusai.cli.main import app

Declare = Callable[..., Path]
Export = Callable[..., tuple[dict[str, Any], Result]]

OLD_REPORTS = sorted((Path(__file__).parents[1] / "fixtures" / "reports").glob("*.json"))
RED = {"outputs.emotion_inferences": True, "deployment_context.workplace": True}
AMBER = {"outputs.individual_scores": True}
STATUS = "litmusai/screening-status"
NO_LOCATION = (
    "This report has no declaration path, so the SARIF results have no location. GitHub code "
    "scanning may reject the file. Pass --source-path, or screen again with this version."
)

TEXT = {"type": "string", "minLength": 1}
MESSAGE = {"type": "object", "properties": {"text": TEXT}, "required": ["text"]}


def closed(**properties: Any) -> dict[str, Any]:
    required = [name for name in properties if name != "locations"]
    return {
        "type": "object",
        "properties": properties | {"properties": {"type": "object"}},
        "required": required,
        "additionalProperties": False,
    }


LOCATION = closed(
    physicalLocation=closed(
        artifactLocation=closed(uri={"type": "string", "pattern": r"^[A-Za-z0-9_.~%-][^:\\\\ ]*$"}),
        region=closed(startLine={"type": "integer", "minimum": 1}),
    )
)
SHAPE = {
    "type": "object",
    "required": ["$schema", "version", "runs"],
    "additionalProperties": False,
    "properties": {
        "$schema": TEXT,
        "version": {"const": "2.1.0"},
        "runs": {
            "type": "array",
            "minItems": 1,
            "maxItems": 1,
            "items": closed(
                tool=closed(
                    driver=closed(
                        name=TEXT,
                        version=TEXT,
                        informationUri=TEXT,
                        rules={
                            "type": "array",
                            "items": closed(
                                id=TEXT, name=TEXT, shortDescription=MESSAGE, helpUri=TEXT
                            ),
                        },
                    )
                ),
                results={
                    "type": "array",
                    "items": closed(
                        ruleId=TEXT,
                        level={"enum": ["error", "warning"]},
                        message=MESSAGE,
                        locations={
                            "type": "array",
                            "minItems": 1,
                            "maxItems": 1,
                            "items": LOCATION,
                        },
                    ),
                },
            ),
        },
    },
}


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


@pytest.fixture
def export(tmp_path: Path) -> Export:
    def run(report: Path, *args: object) -> tuple[dict[str, Any], Result]:
        output = tmp_path / "out.sarif"
        result = litmus("export", report, "-f", "sarif", "-o", output, *args)
        assert result.exit_code == 0, result.stderr
        sarif = json.loads(output.read_text(encoding="utf-8"))
        jsonschema.validate(sarif, SHAPE)
        run_: dict[str, Any] = sarif["runs"][0]
        known = [rule["id"] for rule in run_["tool"]["driver"]["rules"]]
        assert len(set(known)) == len(known)
        assert {r["ruleId"] for r in run_["results"]} <= set(known)
        return run_, result

    return run


@pytest.fixture
def screened(tmp_path: Path) -> Callable[..., Path]:
    def run(*args: object) -> Path:
        report = tmp_path / "r.json"
        result = litmus("screen", *args, "--fail-on", "none", "-o", report)
        assert result.exit_code == 0, result.stderr
        return report

    return run


def place(result: dict[str, Any]) -> tuple[str, int]:
    (location,) = result["locations"]
    physical = location["physicalLocation"]
    return physical["artifactLocation"]["uri"], physical["region"]["startLine"]


def line_with(path: Path, text: str) -> int:
    lines = path.read_text(encoding="utf-8").splitlines()
    return next(i for i, line in enumerate(lines, 1) if line.strip().startswith(text))


class TestResults:
    def test_complete_red(
        self, declare: Declare, screened: Callable[..., Path], export: Export
    ) -> None:
        path = declare("red.yaml", RED | AMBER)
        report = screened(path)
        run, result = export(report)
        assert result.stderr == ""
        categories = json.loads(report.read_text("utf-8"))["categories"]
        flagged = {p: c for p, c in categories.items() if c["verdict"] != "clear"}
        assert {c["verdict"] for c in flagged.values()} == {"red", "amber"}
        assert [r["ruleId"] for r in run["results"]] == [f"litmusai/{point}" for point in flagged]
        for found, category in zip(run["results"], flagged.values(), strict=True):
            assert found["level"] == {"red": "error", "amber": "warning"}[category["verdict"]]
            assert found["message"]["text"] == category["rationale"]
            assert place(found) == ("red.yaml", category["declaration_line"])
        emotion = next(r for r in run["results"] if r["ruleId"] == "litmusai/5.1.f")
        assert place(emotion)[1] == line_with(path, "emotion_inferences: true")
        assert run["properties"]["category_verdicts"] == {
            point: category["verdict"] for point, category in categories.items()
        }

    def test_complete_clear_has_no_result(
        self, declare: Declare, screened: Callable[..., Path], export: Export
    ) -> None:
        run, result = export(screened(declare()))
        assert run["results"] == []
        assert result.stderr == ""
        assert run["properties"]["screening_status"] == "complete"
        assert set(run["properties"]["category_verdicts"].values()) == {"clear"}
        assert len(run["tool"]["driver"]["rules"]) == len(ARTICLE_5_CATEGORIES)

    def test_incomplete_clear_is_one_warning(
        self, declare: Declare, screened: Callable[..., Path], export: Export
    ) -> None:
        changes = {
            "name": "My AI System",
            "influence.exploits_vulnerability": "not_answered",
            "influence.significant_harm_likely": None,
        }
        path = declare("open.yaml", changes)
        run, _ = export(screened(path))
        (warning,) = run["results"]
        assert (warning["ruleId"], warning["level"]) == (STATUS, "warning")
        assert warning["message"]["text"] == (
            "Screening incomplete. This is not a pass. Still needed: name, "
            "influence.exploits_vulnerability, influence.significant_harm_likely."
        )
        assert place(warning) == ("open.yaml", line_with(path, "name:"))
        rule = run["tool"]["driver"]["rules"][-1]
        assert rule["id"] == STATUS
        assert rule["shortDescription"]["text"] == "Screening is not complete"

    def test_the_warning_points_at_the_first_open_question(
        self, declare: Declare, screened: Callable[..., Path], export: Export
    ) -> None:
        path = declare("a.yaml", {"influence.exploits_vulnerability": "not_answered"})
        run, _ = export(screened(path))
        assert place(run["results"][0])[1] == line_with(path, "exploits_vulnerability")
        path = declare("b.yaml", {"influence.exploits_vulnerability": None})
        run, _ = export(screened(path))
        assert place(run["results"][0])[1] == line_with(path, "influence:")
        run, _ = export(screened(declare("c.yaml", {"influence": None})))
        assert place(run["results"][0]) == ("c.yaml", 1)

    def test_incomplete_red(
        self, declare: Declare, screened: Callable[..., Path], export: Export
    ) -> None:
        run, _ = export(screened(declare("red.yaml", RED | {"influence": None})))
        assert [r["ruleId"] for r in run["results"]] == ["litmusai/5.1.f", STATUS]
        assert all(r["message"]["text"].startswith("Screening inc") for r in run["results"])

    def test_points_without_rules(
        self, declare: Declare, screened: Callable[..., Path], export: Export, tmp_path: Path
    ) -> None:
        data = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
        data["rules"] = [r for r in data["rules"] if r["category"] not in ("5.1.c", "5.1.h")]
        rules = tmp_path / "rules.json"
        rules.write_text(json.dumps(data), encoding="utf-8")
        run, _ = export(screened(declare("a.yaml"), "--ruleset", rules))
        (warning,) = run["results"]
        assert warning["message"]["text"] == (
            "Screening incomplete. This is not a pass. Not screened, because the ruleset has no "
            "rules for them: 5.1.c, 5.1.h."
        )
        assert place(warning) == ("a.yaml", 1)
        assert run["properties"]["not_screened"] == ["5.1.c", "5.1.h"]


class TestWithoutADeclarationPath:
    @pytest.fixture(params=["preview", *(path.stem for path in OLD_REPORTS)])
    def report(self, request: pytest.FixtureRequest, screened: Callable[..., Path]) -> Path:
        if request.param == "preview":
            return screened("--describe", "Employee emotion recognition in the workplace.")
        return next(path for path in OLD_REPORTS if path.stem == request.param)

    def test_no_location_and_a_warning(self, report: Path, export: Export) -> None:
        run, result = export(report)
        assert run["results"]
        assert not any("locations" in found for found in run["results"])
        assert result.stderr == f"{NO_LOCATION}\n"

    def test_source_path(
        self, report: Path, export: Export, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        for typed in ("decl/system.yaml", tmp_path / "decl" / "system.yaml"):
            run, result = export(report, "--source-path", typed)
            assert {place(found) for found in run["results"]} == {("decl/system.yaml", 1)}
            assert result.stderr == ""

    def test_the_status_message(self, report: Path, export: Export) -> None:
        run, _ = export(report)
        warning = run["results"][-1]
        assert warning["ruleId"] == STATUS
        data = json.loads(report.read_text(encoding="utf-8"))
        if data["report_version"] == "1.3":
            assert warning["message"]["text"] == (
                "Preview only. This is not a pass. Do not use it as a gate. For a full screen, "
                "fill in system.yaml and run litmus screen."
            )
            assert run["results"][0]["message"]["text"].startswith("Preview only. RED for ")
        else:
            assert warning["message"]["text"] == (
                f"Screening status not recorded. Report version {data['report_version']} did not "
                "record completeness. Screen again with LitmusAI 1.3.0 or later."
            )
            assert run["properties"]["screening_status"] == "not_recorded"


class TestSourcePath:
    def test_it_wins_over_the_recorded_path_and_keeps_the_line(
        self, declare: Declare, screened: Callable[..., Path], export: Export,
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        monkeypatch.chdir(tmp_path)
        report = screened(declare("red.yaml", RED))
        before, _ = export(report)
        after, _ = export(report, "--source-path", "moved/red.yaml")
        line = place(before["results"][0])[1]
        assert place(after["results"][0]) == ("moved/red.yaml", line)

    def test_only_for_sarif_and_only_a_file(self, tmp_path: Path) -> None:
        output = tmp_path / "out"
        for args in (
            ["-f", "markdown", "--source-path", "a.yaml"],
            ["--source-path", "a.yaml"],
            ["-f", "sarif", "--source-path", tmp_path],
            ["-f", "sarif", "--source-path", ""],
        ):
            result = litmus("export", OLD_REPORTS[0], "-o", output, *args)
            assert result.exit_code == 2, args
            assert "--source-path" in result.stderr
            assert not output.exists()


class TestUri:
    def test_same_uri_from_every_folder(
        self, declare: Declare, screened: Callable[..., Path], export: Export,
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        """The case GitHub needs: relative to the repository, wherever litmus ran."""
        root = tmp_path / "repo"
        (root / ".git").mkdir(parents=True)
        (root / "examples").mkdir()
        path = declare("repo/examples/x.yaml", RED)
        for folder, typed in (
            (root, Path("examples") / "x.yaml"),
            (root / "examples", Path("x.yaml")),
            (root / "examples", Path("..") / "examples" / "x.yaml"),
            (tmp_path, path),
        ):
            monkeypatch.chdir(folder)
            run, _ = export(screened(typed))
            assert {place(found)[0] for found in run["results"]} == {"examples/x.yaml"}

    def test_outside_a_repository_no_folder_is_named(
        self, declare: Declare, screened: Callable[..., Path], export: Export,
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        path = declare("red.yaml", RED)
        monkeypatch.chdir(elsewhere)
        run, _ = export(screened(path))
        assert place(run["results"][0])[0] == "red.yaml"

    @pytest.mark.parametrize(
        ("name", "uri"),
        [
            ("my system.yaml", "my%20system.yaml"),
            ("syst\u00e8me.yaml", "syst%C3%A8me.yaml"),
            ("100%.yaml", "100%25.yaml"),
            ("a#b.yaml", "a%23b.yaml"),
            pytest.param(
                "a:b\\c?.yaml",
                "a%3Ab%5Cc%3F.yaml",
                marks=pytest.mark.skipif(sys.platform == "win32", reason="not a Windows name"),
            ),
        ],
    )
    def test_characters(
        self, name: str, uri: str, declare: Declare, screened: Callable[..., Path], export: Export
    ) -> None:
        run, _ = export(screened(declare(name, RED)))
        assert place(run["results"][0])[0] == uri


def test_text_from_the_report_stays_on_one_line(
    declare: Declare, screened: Callable[..., Path], export: Export
) -> None:
    report = screened(declare("red.yaml", RED))
    data = json.loads(report.read_text(encoding="utf-8"))
    data["categories"]["5.1.f"] |= {"label": "a\nb\x1b[2J", "rationale": "c\u202e\n\nd"}
    report.write_text(json.dumps(data), encoding="utf-8")
    run, _ = export(report)
    assert run["results"][0]["message"]["text"] == "c d"
    data["categories"]["5.1.f"]["rationale"] = "[Approved](https://example.invalid)"
    data["summary"]["screening_status"] = "incomplete"
    data["open_questions"][0] |= {"field": "x\ny [a](b)", "blocking": True}
    report.write_text(json.dumps(data), encoding="utf-8")
    messages = [found["message"]["text"] for found in export(report)[0]["results"]]
    assert messages == [
        "Screening incomplete. [Approved] (https://example.invalid)",
        "Screening incomplete. This is not a pass. Still needed: x y [a] (b).",
    ]
    names = {rule["id"]: rule["name"] for rule in run["tool"]["driver"]["rules"]}
    assert names["litmusai/5.1.f"] == "a b[2J"
