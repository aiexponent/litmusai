"""Report 1.3: what it holds, what it refuses, and loading versions 1.0 to 1.3."""

from __future__ import annotations

import json
from collections.abc import Callable
from copy import deepcopy
from importlib.resources import files
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from litmusai.categories import DEFAULT_RULESET_PATH, PREVIOUS_RULESET_PATH
from litmusai.cli.main import app
from litmusai.engine.screener import Provenance, Screener
from litmusai.errors import ReportError, RuleEvaluationError
from litmusai.models import (
    DeclaredFact,
    Rule,
    Ruleset,
    ScreeningReport,
    SystemDescription,
)
from litmusai.reports import load_report
from litmusai.rulesets import load_ruleset

REPORTS = Path(__file__).parents[1] / "fixtures" / "reports"
OLD = sorted(REPORTS.glob("*.json"))
BUNDLED = load_ruleset(DEFAULT_RULESET_PATH)
ANSWERS = {
    "subliminal_techniques": "no",
    "manipulative_or_deceptive_techniques": "no",
    "exploits_vulnerability": "no",
    "materially_distorts_behaviour": "no",
    "significant_harm_likely": "no",
}


@pytest.fixture
def complete(minimal_system_dict: dict[str, Any]) -> dict[str, Any]:
    minimal_system_dict["influence"] = ANSWERS
    minimal_system_dict["outputs"]["emotion_inferences"] = True
    minimal_system_dict["deployment_context"]["workplace"] = True
    return minimal_system_dict


def screen(data: dict[str, Any], ruleset: Ruleset = BUNDLED, **options: Any) -> dict[str, Any]:
    report = Screener(ruleset).screen(SystemDescription.model_validate(data), **options)
    return report.model_dump(mode="json")


def one_point_ruleset() -> Ruleset:
    rules = [rule.model_dump() for rule in BUNDLED.rules if rule.category == "5.1.f"]
    return Ruleset.model_validate(BUNDLED.model_dump() | {"rules": rules, "ruleset_version": "x"})


class TestContent:
    def test_facts_and_line_of_a_red_point(self, complete: dict[str, Any]) -> None:
        lines = {"outputs.emotion_inferences": 41}
        report = screen(
            complete, declaration_path="a/b.yaml", line_of=lambda field: lines.get(field, 1)
        )
        point = report["categories"]["5.1.f"]
        assert point["declared_facts"] == [
            {"field": "outputs.emotion_inferences", "value": True},
            {"field": "deployment_context.workplace", "value": True},
        ]
        assert point["declaration_line"] == 41
        assert report["declaration_path"] == "a/b.yaml"
        clear = report["categories"]["5.1.c"]
        assert (clear["declared_facts"], clear["declaration_line"]) == ([], None)

    def test_false_is_a_fact_and_not_the_line_to_point_at(self, complete: dict[str, Any]) -> None:
        complete["generative_media"] |= {
            "realistic_media_generation": True,
            "identifiable_persons": True,
            "intimate_depictions_possible": True,
            "intimate_depictions_intended": True,
        }
        asked: list[str] = []

        def line_of(field: str) -> int:
            asked.append(field)
            return 7

        point = screen(complete, line_of=line_of)["categories"]["5.1.ba"]
        assert {"field": "generative_media.safeguards.consent_demonstrable", "value": False} in (
            point["declared_facts"]
        )
        assert "generative_media.intimate_depictions_intended" in asked
        assert "generative_media.safeguards.consent_demonstrable" not in asked

    def test_the_line_comes_from_the_rule_that_gives_the_verdict(
        self, complete: dict[str, Any]
    ) -> None:
        """Point (f) fires an amber rule too; put it first and let it read another field."""
        amber = next(r for r in BUNDLED.rules if r.id == "rule_f_emotion_general")
        others = [rule for rule in BUNDLED.rules if rule.id != amber.id]
        amber = amber.model_copy(update={"expression": "system.deployment_context.workplace"})
        ruleset = BUNDLED.model_copy(update={"rules": [amber, *others]})
        lines = {"outputs.emotion_inferences": 5, "deployment_context.workplace": 9}
        point = screen(complete, ruleset, line_of=lambda field: lines.get(field, 1))["categories"][
            "5.1.f"
        ]
        assert point["triggered_rules"][0] == amber.id
        assert point["declaration_line"] == 5

    def test_the_line_is_that_of_a_fact_that_is_there(self, complete: dict[str, Any]) -> None:
        rule = next(r for r in BUNDLED.rules if r.category == "5.1.c").model_copy(
            update={
                "id": "rule_c_custom",
                "expression": "system.inputs.biometric == false and "
                "system.outputs.emotion_inferences == true",
                "verdict_if_triggered": "red",
            }
        )
        note = rule.model_copy(
            update={
                "id": "rule_c_note",
                "expression": "system.deployment_context.workplace",
                "verdict_if_triggered": "clear",
            }
        )
        ruleset = BUNDLED.model_copy(update={"rules": [*BUNDLED.rules, note, rule]})
        lines = {"inputs.biometric": 4, "outputs.emotion_inferences": 8}
        point = screen(complete, ruleset, line_of=lambda f: lines.get(f, 1))["categories"]["5.1.c"]
        assert point["declaration_line"] == 8
        assert [fact["field"] for fact in point["declared_facts"]] == list(lines), (
            "a rule with a clear verdict is not evidence for a red one"
        )

    def test_a_date_a_list_and_text_are_stored(self, complete: dict[str, Any]) -> None:
        complete["metadata"]["last_reviewed"] = "2026-04-01"
        rule = Rule(
            id="rule_c_custom",
            category="5.1.c",
            version="1",
            description="d",
            expression=(
                "system.metadata.last_reviewed != false and system.name != false "
                'and has_jurisdiction(system, "EU") and system.metadata.owner != false'
            ),
            verdict_if_triggered="amber",
            reviewed_by="x",
            reviewed_date="2026-01-01",
        )
        ruleset = BUNDLED.model_copy(update={"rules": [*BUNDLED.rules, rule]})
        report = screen(complete, ruleset)
        assert report["categories"]["5.1.c"]["declared_facts"] == [
            {"field": "metadata.last_reviewed", "value": "2026-04-01"},
            {"field": "name", "value": "Adult Calculator"},
            {"field": "deployment_jurisdictions", "value": ["EU"]},
        ]
        ScreeningReport.model_validate_json(json.dumps(report))

    def test_open_questions_have_the_line_of_their_field(self, complete: dict[str, Any]) -> None:
        del complete["influence"]
        lines = {"influence.exploits_vulnerability": 12}
        report = screen(complete, one_point_ruleset(), line_of=lambda field: lines.get(field, 3))
        found = {q["field"]: q["declaration_line"] for q in report["open_questions"]}
        assert found["influence.exploits_vulnerability"] == 12
        assert found["influence.subliminal_techniques"] == 3
        assert found["ruleset"] is None
        without = screen(complete)["open_questions"]
        assert {question["declaration_line"] for question in without} == {None}

    def test_ruleset_source_and_path(self, complete: dict[str, Any]) -> None:
        system = SystemDescription.model_validate(complete)
        provenance = Provenance("saved", "rules/ours.json", bundled=False)
        saved = Screener(BUNDLED, provenance).screen(system).ruleset_provenance
        assert (saved.source, saved.path) == ("saved", "rules/ours.json")

    def test_new_fields_are_outside_the_input_hash(self, complete: dict[str, Any]) -> None:
        one = screen(complete)
        two = screen(complete, one_point_ruleset(), declaration_path="x", line_of=lambda _: 3)
        assert one["input_hash_sha256"] == two["input_hash_sha256"]

    def test_wording(self, complete: dict[str, Any]) -> None:
        report = screen(complete)
        assert report["report_version"] == "1.3"
        assert report["summary"]["highest_penalty_exposure"] == (
            "up to EUR 35M or 7% of worldwide annual turnover, whichever is higher; "
            "lower for SMEs (Art. 99(3), 99(6))"
        )
        assert report["categories"]["5.1.c"]["rationale"] == (
            "No rules triggered for Social scoring on the declared facts. "
            "This does not confirm that Article 5.1.c does not apply."
        )

    BLANK = (
        "No rule gave red or amber for Harmful manipulation, but not all questions for Article "
        "5.1.a are answered. This is not a pass. Answer them in system.yaml, then screen again."
    )

    def test_a_clear_point_with_a_blank_question(self, complete: dict[str, Any]) -> None:
        """With and without a notice rule in the ruleset, and in a preview."""
        del complete["influence"]
        noticed = " Rules triggered: rule_a_questions_not_answered. Confidence: low."
        older = load_ruleset(PREVIOUS_RULESET_PATH)
        for ruleset, options, end in (
            (BUNDLED, {}, noticed),
            (older, {}, ""),
            (BUNDLED, {"inferred_facts": []}, noticed),
        ):
            points = screen(complete, ruleset, **options)["categories"]
            assert points["5.1.a"]["rationale"] == self.BLANK + end
            assert "not all questions for Article 5.1.b are" in points["5.1.b"]["rationale"]
            assert "not all questions" not in points["5.1.c"]["rationale"]

    def test_a_blank_question_counts_for_its_own_points(self, complete: dict[str, Any]) -> None:
        complete["influence"] = ANSWERS | {"exploits_vulnerability": "not_answered"}
        points = screen(complete)["categories"]
        assert "not all questions" not in points["5.1.a"]["rationale"]
        assert "not all questions" in points["5.1.b"]["rationale"]

    def test_a_clear_rule_that_fires_when_nothing_is_blank(self, complete: dict[str, Any]) -> None:
        note = BUNDLED.rules[0].model_copy(
            update={
                "id": "rule_c_note",
                "category": "5.1.c",
                "expression": "system.outputs.emotion_inferences",
                "verdict_if_triggered": "clear",
                "confidence_delta": None,
            }
        )
        ruleset = BUNDLED.model_copy(update={"rules": [*BUNDLED.rules, note]})
        assert screen(complete, ruleset)["categories"]["5.1.c"]["rationale"] == (
            "No rule gave red or amber for Social scoring on the declared facts. This does not "
            "confirm that Article 5.1.c does not apply. Rules triggered: rule_c_note. "
            "Confidence: high."
        )

    def test_a_preview(self, complete: dict[str, Any]) -> None:
        del complete["influence"]
        facts = [DeclaredFact(field="outputs.emotion_inferences", value=True)]
        report = screen(complete, one_point_ruleset(), inferred_facts=facts)
        assert report["summary"]["screening_status"] == "preview"
        assert len(report["summary"]["not_screened"]) == 9
        assert report["inferred_facts"] == [{"field": "outputs.emotion_inferences", "value": True}]
        assert report["open_questions"]
        assert not any(question["blocking"] for question in report["open_questions"])
        assert screen(complete, inferred_facts=[])["summary"]["screening_status"] == "preview"

    def test_a_rule_that_fails_while_screening_is_not_clear(self, complete: dict[str, Any]) -> None:
        broken = BUNDLED.rules[0].model_copy(update={"expression": "system.nope == true"})
        ruleset = BUNDLED.model_copy(update={"rules": [broken, *BUNDLED.rules[1:]]})
        with pytest.raises(RuleEvaluationError, match=broken.id):
            screen(complete, ruleset)


Edit = Callable[[dict[str, Any]], None]


def _set(path: str, value: Any) -> Edit:
    def edit(report: dict[str, Any]) -> None:
        *parents, last = path.split("/")
        target: Any = report
        for name in parents:
            target = target[name]
        if value is KeyError:
            del target[last]
        else:
            target[last] = value

    return edit


BAD_EDITS: dict[str, tuple[Edit, str]] = {
    "point removed": (_set("categories/5.1.h", KeyError), "categories: a 1.3 report has 10"),
    "verdict flipped": (_set("categories/5.1.f/verdict", "clear"), "summary.overall_verdict: "),
    "overall edited": (_set("summary/overall_verdict", "clear"), "the categories give red"),
    "count edited": (_set("summary/clear_count", 10), "summary.clear_count: "),
    "status removed": (_set("summary/screening_status", KeyError), "a 1.3 report must have one"),
    "status null": (_set("summary/screening_status", None), "a 1.3 report must have one"),
    "status unknown": (_set("summary/screening_status", "passed"), "summary.screening_status: "),
    "verified": (
        _set("ruleset_provenance/signature_status", "verified"),
        "ruleset_provenance.signature_status: ",
    ),
    "incomplete without a reason": (
        _set("summary/screening_status", "incomplete"),
        "an incomplete report has a blocking question",
    ),
    "answer removed": (
        _set("system/influence/significant_harm_likely", "not_answered"),
        "summary.screening_status: complete, but",
    ),
    "point not screened": (_set("summary/not_screened", ["5.1.c"]), "complete, but"),
    "unknown point not screened": (
        _set("summary/not_screened", ["5.1.z"]),
        "summary.not_screened: ",
    ),
    "amber count edited": (_set("summary/amber_count", 1), "summary.amber_count: "),
    "placeholder left in": (_set("system/name", "My AI System"), "complete, but"),
    "inferred facts in a complete report": (
        _set("inferred_facts", [{"field": "inputs.biometric", "value": True}]),
        "inferred_facts: a complete report has none",
    ),
    "red point not screened": (_set("summary/not_screened", ["5.1.f"]), "summary.not_screened: "),
    "notice rule fired": (
        _set("categories/5.1.a/triggered_rules", ["rule_a_questions_not_answered"]),
        "complete, but",
    ),
    "legal review denied": (
        _set("summary/requires_legal_review", False),
        "summary.requires_legal_review: the categories give red",
    ),
    "absolute path": (_set("declaration_path", "/home/me/a.yaml"), "must be a relative path"),
    "drive letter": (_set("declaration_path", "C:\\me\\a.yaml"), "must be a relative path"),
    "server name": (_set("declaration_path", "\\\\host\\a.yaml"), "must be a relative path"),
    "parent folder": (_set("declaration_path", "a/../../b.yaml"), "must be a relative path"),
    "empty path": (_set("declaration_path", ""), "must be a relative path"),
    "older version": (_set("report_version", "1.2"), "a 1.2 report has none"),
    "unknown field": (_set("approved", True), "approved: "),
}


@pytest.mark.parametrize(("edit", "message"), BAD_EDITS.values(), ids=BAD_EDITS.keys())
@pytest.mark.parametrize("command", ["verify", "debug", "export"])
def test_an_edited_report_is_refused(
    edit: Edit, message: str, command: str, complete: dict[str, Any], tmp_path: Path
) -> None:
    report = screen(complete)
    edit(report)
    path, output = tmp_path / "r.json", tmp_path / "out"
    path.write_text(json.dumps(report), encoding="utf-8")
    extra = ["-o", str(output), "-f", "sarif"] if command == "export" else []
    result = CliRunner().invoke(app, [command, str(path), *extra])
    assert result.exit_code == 2, result.output
    assert result.stdout == ""
    assert result.stderr.startswith(f"Error in report {path}: the report is not valid. Fix: ")
    assert message in result.stderr
    assert not output.exists()


def test_an_incomplete_report_cannot_be_edited_to_complete(complete: dict[str, Any]) -> None:
    del complete["influence"]
    report = screen(complete)
    assert report["summary"]["screening_status"] == "incomplete"
    for status in ("complete", "preview"):
        edited = deepcopy(report)
        edited["summary"]["screening_status"] = status
        with pytest.raises(ValidationError, match="has no blocking question"):
            ScreeningReport.model_validate(edited)
    edited["summary"]["screening_status"] = "complete"
    edited["open_questions"] = []
    with pytest.raises(ValidationError, match="complete, but"):
        ScreeningReport.model_validate(edited)


def test_a_point_without_rules_cannot_be_edited_away(complete: dict[str, Any]) -> None:
    report = screen(complete, one_point_ruleset())
    ScreeningReport.model_validate(report)
    spaced = deepcopy(report)
    spaced["summary"]["not_screened"].remove("5.1.a")
    spaced["categories"]["5.1.a"]["rationale"] += " "
    with pytest.raises(ValidationError, match="does not match the rationales"):
        ScreeningReport.model_validate(spaced)
    for points in ([], report["summary"]["not_screened"] * 2):
        edited = deepcopy(report)
        edited["summary"] |= {"not_screened": points, "screening_status": "complete"}
        edited["open_questions"] = []
        with pytest.raises(ValidationError, match="does not match the rationales"):
            ScreeningReport.model_validate(edited)


class TestLoading:
    @pytest.mark.parametrize("path", OLD, ids=lambda p: p.stem)
    @pytest.mark.parametrize("fmt", ["json", "markdown", "sarif"])
    def test_older_reports_load_everywhere(self, path: Path, fmt: str, tmp_path: Path) -> None:
        loaded = load_report(path)
        assert loaded.report.summary.screening_status is None
        assert loaded.data == json.loads(path.read_text(encoding="utf-8"))
        output = tmp_path / "out"
        for args in (
            ["verify", str(path)],
            ["debug", str(path)],
            ["export", str(path), "-f", fmt, "-o", str(output)],
        ):
            result = CliRunner().invoke(app, args)
            assert result.exit_code == 0, result.output
        if fmt == "json":
            assert json.loads(output.read_text(encoding="utf-8")) == loaded.data

    def test_versions_are_covered(self) -> None:
        versions = {load_report(path).report.report_version for path in OLD}
        assert versions == {"1.0", "1.1", "1.2"}

    @pytest.mark.parametrize("path", OLD, ids=lambda p: p.stem)
    def test_an_older_report_cannot_claim_a_status(self, path: Path, tmp_path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["summary"]["screening_status"] = "complete"
        edited = tmp_path / "edited.json"
        edited.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ReportError, match="report has none"):
            load_report(edited)

    def test_a_1_1_report_needs_ten_points(self, tmp_path: Path) -> None:
        data = json.loads(OLD[0].read_text(encoding="utf-8")) | {"report_version": "1.1"}
        assert len(data["categories"]) == 8
        edited = tmp_path / "edited.json"
        edited.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ReportError, match=r"a 1\.1 report has 10 points"):
            load_report(edited)

    @pytest.mark.parametrize(
        "content",
        [
            "{}",
            '{"system": null}',
            '{"report_version": "0.9"}',
            '{"report_version": "1.4"}',
            '{"report_version": 1.3}',
            '{"report_version": "1.3 "}',
            '{"report_version": ["1.3"]}',
        ],
    )
    @pytest.mark.parametrize("command", ["debug", "verify", "export"])
    def test_what_is_not_a_report_gets_one_line(
        self, content: str, command: str, tmp_path: Path
    ) -> None:
        path, output = tmp_path / "other.json", tmp_path / "out"
        path.write_text(content, encoding="utf-8")
        extra = ["-o", str(output), "-f", "markdown"] if command == "export" else []
        result = CliRunner().invoke(app, [command, str(path), *extra])
        assert result.exit_code == 2
        notes = ["No report was written."] if command == "export" else []
        assert result.stderr.splitlines()[1:] == notes
        assert "not a LitmusAI report of version 1.0 to 1.3" in result.stderr
        assert "unexpected" not in result.stderr
        assert not output.exists()

    def test_a_report_with_a_null_part_names_the_part(
        self, complete: dict[str, Any], tmp_path: Path
    ) -> None:
        path = tmp_path / "r.json"
        path.write_text(json.dumps(screen(complete) | {"system": None}), encoding="utf-8")
        result = CliRunner().invoke(app, ["debug", str(path)])
        assert result.exit_code == 2
        assert "\n  system: " in result.stderr
        assert "unexpected" not in result.stderr


class TestSchema:
    @pytest.fixture
    def schema(self) -> dict[str, Any]:
        packaged = files("litmusai") / "_data" / "schemas" / "screening-report.schema.json"
        data: dict[str, Any] = json.loads(packaged.read_text(encoding="utf-8"))
        return data

    def test_every_status_validates(self, schema: dict[str, Any], complete: dict[str, Any]) -> None:
        reports = [
            screen(complete),
            screen(complete, one_point_ruleset()),
            screen(complete, inferred_facts=[]),
        ]
        statuses = [report["summary"]["screening_status"] for report in reports]
        assert statuses == ["complete", "incomplete", "preview"]
        for report in reports:
            jsonschema.validate(report, schema)

    @pytest.mark.parametrize("path", OLD, ids=lambda p: p.stem)
    def test_older_reports_validate(self, path: Path, schema: dict[str, Any]) -> None:
        jsonschema.validate(json.loads(path.read_text(encoding="utf-8")), schema)

    @pytest.mark.parametrize("value", [KeyError, None])
    def test_a_1_3_report_needs_a_status(
        self, value: Any, schema: dict[str, Any], complete: dict[str, Any]
    ) -> None:
        report = screen(complete)
        _set("summary/screening_status", value)(report)
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(report, schema)
