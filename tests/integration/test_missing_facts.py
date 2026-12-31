"""A fact that is not in the file makes the screen incomplete. It is never a declared fact."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.commands.init import _TEMPLATE
from litmusai.cli.main import app
from litmusai.engine.completeness import FACTS
from litmusai.engine.screener import Screener
from litmusai.models import ScreeningReport, SystemDescription
from litmusai.models.system import FACT_BLOCKS, facts_not_given
from litmusai.rulesets import load_ruleset

Declare = Callable[..., Path]

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ALL = [fact for block in FACT_BLOCKS for fact in FACTS[block]]
NOTE = "A fact that is not in the file was read as false for this screen."
INCOMPLETE = "Screening status: INCOMPLETE. This is not a pass."


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


def reported(path: Path) -> dict[str, Any]:
    output = path.with_suffix(".json")
    litmus("screen", path, "-o", output, "--fail-on", "none")
    report: dict[str, Any] = json.loads(output.read_text(encoding="utf-8"))
    return report


def markdown(path: Path) -> str:
    reported(path)
    output = path.with_suffix(".md")
    assert (
        litmus("export", path.with_suffix(".json"), "-f", "markdown", "-o", output).exit_code == 0
    )
    return output.read_text(encoding="utf-8")


def blocking(report: dict[str, Any]) -> list[str]:
    return [q["field"] for q in report["open_questions"] if q["blocking"]]


def codes(path: Path) -> list[int]:
    return [litmus("screen", path, "--fail-on", t).exit_code for t in ("red", "amber", "none")]


def without(text: str, field: str) -> str:
    """The template or an example without the line of one fact."""
    name = field.rsplit(".", 1)[1]
    block = field.split(".")[0]
    start = text.index(f"\n{block}:")
    shortened, count = re.subn(rf"\n +{name}:[^\n]*", "", text[start:], count=1)
    assert count == 1
    return text[:start] + shortened


def test_the_template_writes_every_fact() -> None:
    template = SystemDescription.model_validate(yaml.safe_load(_TEMPLATE))
    assert facts_not_given(template) == []
    assert len(ALL) == 35
    assert {"inputs.other", "generative_media.safeguards.documented"} <= set(ALL)
    # Every block with a true or false field is a block of facts.
    schema = SystemDescription.model_json_schema()["$defs"]
    with_flags = {
        name
        for name, model in schema.items()
        if any(field.get("type") == "boolean" for field in model["properties"].values())
    }
    assert with_flags == {
        "SystemInputs", "SystemOutputs", "DeploymentContext",
        "GenerativeMedia", "GenerativeMediaSafeguards",
    }  # fmt: skip


@pytest.mark.parametrize("field", ALL)
def test_one_fact_missing(field: str, tmp_path: Path) -> None:
    """The line is deleted from a complete, clear file."""
    path = tmp_path / "system.yaml"
    path.write_text(without((EXAMPLES / "example-clear.yaml").read_text("utf-8"), field), "utf-8")
    assert codes(path) == [4, 4, 0]
    report = reported(path)
    assert report["summary"]["screening_status"] == "incomplete"
    assert report["summary"]["overall_verdict"] == "clear"
    assert blocking(report) == [field]
    question = report["open_questions"][0]
    if field.endswith(".other"):
        assert question["why_it_matters"] == "The file does not say. It was read as empty."
    else:
        assert question["question"] == "Is this true or false for the system?"
        assert question["why_it_matters"] == "The file does not say. It was read as false."
    shown = litmus("screen", path).stdout.splitlines()
    assert f"    {field}: not in the file" in shown
    assert ("  " + NOTE in shown) is not field.endswith(".other")
    assert litmus("screen", path, "-q").stderr.splitlines()[-1] == f"{INCOMPLETE} Needed: {field}."


def test_the_red_example_without_the_line_that_makes_it_red(tmp_path: Path) -> None:
    path = tmp_path / "red.yaml"
    text = (EXAMPLES / "example-red.yaml").read_text("utf-8")
    path.write_text(without(text, "outputs.emotion_inferences"), "utf-8")
    assert codes(path) == [4, 4, 0]
    result = litmus("screen", path)
    assert result.stdout.index(INCOMPLETE) < result.stdout.index(
        "Overall verdict: CLEAR on partial"
    )
    assert "The required answers are present" not in result.stdout
    report = reported(path)
    (question,) = (q for q in report["open_questions"] if q["blocking"])
    assert question["points"] == ["5.1.f"]
    assert question["declaration_line"] == text[: text.index("\noutputs:")].count("\n") + 2
    point = report["categories"]["5.1.f"]
    assert point["confidence"] == "low"
    assert point["rationale"].startswith(
        "No rule gave red or amber for Emotion inference (workplace/education), but the file does "
        "not state every fact for Article 5.1.f. This is not a pass. State them in system.yaml, "
        "then screen again."
    )
    # A point whose facts are all there keeps its confidence and its text.
    assert report["categories"]["5.1.c"]["confidence"] == "high"
    assert "on the declared facts" in report["categories"]["5.1.c"]["rationale"]
    shown = markdown(path)
    assert (
        "- outputs.emotion_inferences: not in the file. Is this true or false for the system? "
        "The file does not say. It was read as false.\n"
    ) in shown
    assert f"{NOTE}\n\nFill these in, then screen again.\n" in shown


@pytest.mark.parametrize("block", [*FACT_BLOCKS, "generative_media.safeguards"])
def test_a_whole_block_missing(block: str, declare: Declare) -> None:
    path = declare("system.yaml", {block: None})
    assert codes(path) == [4, 4, 0]
    assert blocking(reported(path)) == FACTS[block]
    line = f"{block}: not in the file (all {len(FACTS[block])} facts)"
    lines = litmus("screen", path).stdout.splitlines()
    listed = lines[lines.index("  The verdict below rests on partial answers. Still needed:") + 1 :]
    assert listed[:3] == [f"    {line}", f"  {NOTE}", "  Fill these in, then screen again."]
    assert litmus("screen", path, "-q").stderr.rstrip().endswith(f"pass. Needed: {block}.")
    first = FACTS[block][0].rsplit(".", 1)[1]
    assert f"- {line}. They are: {first}, " in markdown(path)
    sarif = path.with_suffix(".sarif")
    litmus("export", path.with_suffix(".json"), "-f", "sarif", "-o", sarif)
    assert f"Still needed: {block}." in sarif.read_text("utf-8")


def test_a_file_with_no_facts_at_all(tmp_path: Path) -> None:
    path = tmp_path / "system.yaml"
    path.write_text(
        "name: Mood board\nversion: '1'\nprovider: X\n"
        "purpose: Emotion tracking of employees for managers\nsystem_description: Cameras.\n"
        "deployment_jurisdictions: [EU]\noutput_consumed_in_eu: true\n"
        "subject_population: {categories: [workers]}\n"
        "influence: {subliminal_techniques: no, manipulative_or_deceptive_techniques: no, "
        "exploits_vulnerability: no, materially_distorts_behaviour: no, "
        "significant_harm_likely: no}\n"
    )
    assert codes(path) == [4, 4, 0]
    assert blocking(reported(path)) == ALL
    needed = "Needed: inputs, outputs, deployment_context, generative_media."
    assert needed in litmus("screen", path, "-q").stderr


def test_a_file_from_before_1_1(declare: Declare) -> None:
    old = {
        "generative_media": None,
        "inputs.social_behaviour_data": None,
        "outputs.detrimental_treatment_unrelated_context": None,
    }
    path = declare("old.yaml", old)
    assert codes(path) == [4, 4, 0]
    assert (
        "Needed: inputs.social_behaviour_data, outputs.detrimental_treatment_unrelated_context, "
        "generative_media."
    ) in litmus("screen", path, "-q").stderr
    # Adding the lines changes the status, and neither the verdicts nor the hash.
    before, after = reported(path), reported(declare("new.yaml"))
    assert after["summary"]["screening_status"] == "complete"
    assert before["input_hash_sha256"] == after["input_hash_sha256"]


def test_a_nested_fact_missing_in_a_red_generator(tmp_path: Path) -> None:
    """Point (ba) is red because of a default: the report must not call that declared."""
    path = tmp_path / "ba.yaml"
    field = "generative_media.safeguards.consent_demonstrable"
    path.write_text(without((EXAMPLES / "example-ba-red.yaml").read_text("utf-8"), field), "utf-8")
    assert codes(path) == [1, 1, 0]
    report = reported(path)
    assert report["summary"]["screening_status"] == "incomplete"
    assert blocking(report) == [field]
    point = report["categories"]["5.1.ba"]
    assert point["verdict"] == "red"
    declared = [fact["field"] for fact in point["declared_facts"]]
    assert declared
    assert field not in declared
    shown = markdown(path)
    section = shown[shown.index("### 5.1.ba") :]
    assert f"- {field}: false" not in shown
    assert f"- {field}: Is this true or false for the system?" in section
    assert f"- Answer in the declaration, then screen again: {field}." in section


def test_only_fields_in_the_file_are_declared_facts(declare: Declare) -> None:
    given = {"realistic_media_generation": True, "identifiable_persons": True}
    path = declare("a.yaml", {"generative_media": given})
    report = reported(path)
    declared = {f["field"] for c in report["categories"].values() for f in c["declared_facts"]}
    assert {f for f in declared if f.startswith("generative_media")} == {
        f"generative_media.{name}" for name in given
    }


def test_a_preview_has_no_missing_facts_and_lists_only_what_it_inferred(tmp_path: Path) -> None:
    output = tmp_path / "p.json"
    text = "nudify app that removes clothes from photos of children"
    litmus("screen", "--describe", text, "-o", output)
    report = json.loads(output.read_text("utf-8"))
    declared = [f for c in report["categories"].values() for f in c["declared_facts"]]
    assert declared
    assert all(fact in report["inferred_facts"] for fact in declared)
    # There is no file, so nothing may say that one leaves a fact out.
    assert not {q["field"] for q in report["open_questions"]} & set(ALL)
    assert "the file does not state" not in json.dumps(report)
    assert report["categories"]["5.1.c"]["confidence"] == "high"


def test_a_harmless_preview_does_not_talk_about_missing_facts(tmp_path: Path) -> None:
    """No keyword sets the safeguards of point (ba), and nobody left them out of a file."""
    output, exported = tmp_path / "p.json", tmp_path / "p.md"
    result = litmus("screen", "--describe", "scores loan applicants", "-o", output)
    point = json.loads(output.read_text("utf-8"))["categories"]["5.1.ba"]
    assert (point["verdict"], point["confidence"]) == ("clear", "high")
    assert litmus("export", output, "-f", "markdown", "-o", exported).exit_code == 0
    for text in (result.output, output.read_text("utf-8"), exported.read_text("utf-8")):
        assert "the file does not state every fact" not in text
        assert NOTE not in text


def test_a_missing_fact_lowers_the_confidence_of_clear_points_only(declare: Declare) -> None:
    red = {"outputs.emotion_inferences": True, "deployment_context.workplace": True}
    path = declare("a.yaml", red | {"deployment_context.education": None})
    report = reported(path)
    assert report["open_questions"][0]["points"] == ["5.1.f"]
    assert report["categories"]["5.1.f"]["verdict"] == "red"
    assert report["categories"]["5.1.f"]["confidence"] == "high"


def test_a_fact_two_points_read_names_them_in_the_order_of_the_regulation(
    declare: Declare,
) -> None:
    path = declare("a.yaml", {"deployment_context.law_enforcement_use": None})
    assert reported(path)["open_questions"][0]["points"] == ["5.1.bb", "5.1.h"]


def test_missing_facts_come_before_blank_answers_in_the_rationale(declare: Declare) -> None:
    path = declare("a.yaml", {"outputs.behaviour_predictions": None, "influence": None})
    rationale = reported(path)["categories"]["5.1.a"]["rationale"]
    assert "the file does not state every fact for Article 5.1.a" in rationale


def test_markdown_has_the_note_only_when_a_fact_was_read_as_false(declare: Declare) -> None:
    assert NOTE not in markdown(declare("a.yaml", {"inputs.other": None}))
    assert NOTE not in markdown(declare("b.yaml", {"influence": None}))


def test_a_default_role_is_not_a_declared_fact(declare: Declare) -> None:
    flags = {
        "inputs.biometric": True,
        "deployment_context.public_space": True,
        "deployment_context.real_time_operation": True,
    }

    def facts(path: Path) -> set[str]:
        declared = reported(path)["categories"]["5.1.h"]["declared_facts"]
        return {fact["field"] for fact in declared}

    assert facts(declare("a.yaml", flags)) == set(flags)
    assert facts(declare("b.yaml", flags | {"scope.role": "both"})) == {*flags, "scope.role"}


def test_an_empty_block_gives_no_facts(declare: Declare) -> None:
    assert codes(declare("a.yaml", {"inputs": {}})) == [4, 4, 0]


def test_all_statuses_agree_with_a_custom_ruleset(declare: Declare, tmp_path: Path) -> None:
    """The check is in code: a ruleset that reads none of the missing facts changes nothing."""
    data = json.loads(DEFAULT_RULESET_PATH.read_text("utf-8"))
    for rule in data["rules"]:
        rule["expression"] = 'system.name == "nobody"'
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps(data))
    assert litmus("screen", declare(), "--ruleset", rules).exit_code == 0
    path = declare("b.yaml", {"outputs.emotion_inferences": None})
    assert litmus("screen", path, "--ruleset", rules).exit_code == 4


def test_portfolio_counts_it_as_incomplete(declare: Declare, tmp_path: Path) -> None:
    declare("a.yaml", {"outputs": None})
    assert "Clear but incomplete: 1." in litmus("portfolio", tmp_path).stdout


def test_a_report_built_in_python_cannot_claim_to_be_complete(
    minimal_system_dict: dict[str, Any],
) -> None:
    minimal_system_dict["influence"] = dict.fromkeys(("subliminal_techniques", "manipulative_or_deceptive_techniques", "exploits_vulnerability", "materially_distorts_behaviour", "significant_harm_likely"), "no")  # fmt: skip
    screener = Screener(load_ruleset(DEFAULT_RULESET_PATH))
    report = screener.screen(SystemDescription.model_validate(minimal_system_dict))
    assert report.summary.screening_status == "complete"
    del minimal_system_dict["outputs"]
    system = SystemDescription.model_validate(minimal_system_dict)
    fields = {name: getattr(report, name) for name in ScreeningReport.model_fields}
    with pytest.raises(ValueError, match="complete, but an answer is missing"):
        ScreeningReport(**fields | {"system": system})
