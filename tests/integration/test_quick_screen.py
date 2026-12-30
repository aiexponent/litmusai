"""litmus screen --describe: a preview, never a complete screen."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from litmusai.cli.main import app
from litmusai.engine.hashing import sha256_hash
from litmusai.engine.quickscreen import inferred_facts, quickscreen_to_system

# What litmus-screener 1.2.1 from PyPI inferred from each text.
SNAPSHOT = Path(__file__).parents[1] / "fixtures" / "quick-screen-litmus-screener-1.2.1.json"
TEXTS: list[dict[str, Any]] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["texts"]


def describe(text: str, *args: object) -> Result:
    return CliRunner().invoke(app, ["screen", "--describe", text, *map(str, args)])


@pytest.mark.parametrize("case", TEXTS, ids=lambda case: case["text"][:30])
def test_the_inference_is_that_of_1_2_1(case: dict[str, Any]) -> None:
    system = quickscreen_to_system(case["text"])
    assert sha256_hash(system.model_dump()) == case["sha256"]
    facts = {fact.field: fact.value for fact in inferred_facts(system)}
    population = facts.pop("subject_population.categories", ["general_public"])
    assert population == case["population"]
    assert list(facts) == sorted(case["true_fields"], key=list(facts).index)
    assert set(facts.values()) <= {True}


def test_report_and_terminal_name_the_inferred_facts(tmp_path: Path) -> None:
    output = tmp_path / "r.json"
    result = describe(TEXTS[2]["text"], "-o", output)
    assert result.exit_code == 1
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["summary"]["screening_status"] == "preview"
    assert [fact["field"] for fact in report["inferred_facts"]] == [
        "subject_population.categories",
        "inputs.biometric",
        "inputs.facial_images",
        "inputs.emotional_state_inference",
        "outputs.emotion_inferences",
        "deployment_context.workplace",
    ]
    assert report["declaration_path"] is None
    lines = result.stdout.splitlines()
    start = lines.index("Screening status: PREVIEW. This is not a pass. Do not use it as a gate.")
    assert lines[start + 1 : start + 5] == [
        '  Matches English keywords only. A denial such as "does not infer emotions" is not '
        "understood.",
        "  Inferred from your text: subject_population.categories (general_public, workers), "
        "inputs.biometric, inputs.facial_images, inputs.emotional_state_inference, "
        "outputs.emotion_inferences, deployment_context.workplace",
        "  Check these facts. For a full screen, run litmus init and fill in system.yaml.",
        "",
    ]


def test_no_keyword_matched(tmp_path: Path) -> None:
    output = tmp_path / "r.json"
    result = describe("Nous trions des factures.", "-o", output)
    assert result.exit_code == 0
    assert json.loads(output.read_text(encoding="utf-8"))["inferred_facts"] == []
    assert (
        "  Inferred from your text: nothing. No keyword matched, so a CLEAR here tells you very "
        "little."
    ) in result.stdout.splitlines()


def test_a_denial_is_not_understood() -> None:
    """Pinned on purpose: 1.3.0 labels this limit and does not change it."""
    result = describe("The office camera counts employees and does not infer emotions.")
    assert result.exit_code == 1
    assert "Overall verdict: RED in preview" in result.stdout.splitlines()


@pytest.mark.parametrize("fail_on", ["red", "amber", "none"])
def test_a_preview_never_exits_four(fail_on: str) -> None:
    for case in TEXTS:
        assert describe(case["text"], "--fail-on", fail_on, "-q").exit_code in (0, 1)


def test_the_template_text_is_not_a_placeholder_here(tmp_path: Path) -> None:
    result = describe("Describe what the system does in one sentence.")
    assert result.exit_code == 0
    assert "PREVIEW" in result.stdout


def test_help_states_the_limits() -> None:
    result = CliRunner().invoke(app, ["screen", "--help"], env={"COLUMNS": "200"})
    text = " ".join(result.stdout.replace("│", " ").split())
    assert (
        "Preview from free text. Matches English keywords only and does not understand denials. "
        "Not for gating."
    ) in text
    assert "--describe gives a preview, never a complete screen." in text
