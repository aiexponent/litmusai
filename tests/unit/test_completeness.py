"""When a screen is complete. The checks live in code, whatever ruleset is in use."""

from __future__ import annotations

import hashlib
from itertools import product
from typing import Any

import pytest
import yaml

from litmusai.categories import (
    ARTICLE_5_CATEGORIES,
    DEFAULT_RULESET_PATH,
    PREVIOUS_RULESET_PATH,
    RULESET_DIR,
    V1_0_RULESET_PATH,
)
from litmusai.cli.commands.init import _TEMPLATE
from litmusai.engine.completeness import INFLUENCE, SCOPE, open_questions
from litmusai.engine.screener import Screener
from litmusai.models import Influence, Ruleset, Scope, ScreeningReport, SystemDescription
from litmusai.models.system import PLACEHOLDERS
from litmusai.rulesets import load_ruleset

ANSWERED = dict.fromkeys(Influence.model_fields, "no")
BUNDLED = load_ruleset(DEFAULT_RULESET_PATH)


def without_rules(*ids: str, points: tuple[str, ...] = ()) -> Ruleset:
    rules = [r for r in BUNDLED.rules if r.id not in ids and r.category not in points]
    return Ruleset.model_validate(
        BUNDLED.model_dump() | {"rules": [r.model_dump() for r in rules], "ruleset_version": "x"}
    )


NO_NOTICE_RULES = without_rules("rule_a_questions_not_answered", "rule_b_questions_not_answered")


@pytest.fixture
def base(minimal_system_dict: dict[str, Any]) -> dict[str, Any]:
    return minimal_system_dict | {"influence": dict(ANSWERED)}


def screen(data: dict[str, Any], ruleset: Ruleset = BUNDLED) -> ScreeningReport:
    return Screener(ruleset).screen(SystemDescription.model_validate(data))


def blocking(report: ScreeningReport) -> list[str]:
    return [question.field for question in report.open_questions if question.blocking]


def test_every_influence_answer_given_is_complete(base: dict[str, Any]) -> None:
    report = screen(base)
    assert report.summary.screening_status == "complete"
    assert blocking(report) == []


@pytest.mark.parametrize("ruleset", [BUNDLED, NO_NOTICE_RULES, load_ruleset(PREVIOUS_RULESET_PATH)])
@pytest.mark.parametrize("field", list(ANSWERED))
def test_one_blank_influence_answer_is_incomplete(
    field: str, ruleset: Ruleset, base: dict[str, Any]
) -> None:
    del base["influence"][field]
    report = screen(base, ruleset)
    assert report.summary.screening_status == "incomplete"
    assert blocking(report) == [f"influence.{field}"]


def test_every_combination_of_influence_answers(base: dict[str, Any]) -> None:
    """1,024 combinations: incomplete exactly when one of the five is not answered."""
    amber_and_blank = 0
    screener = Screener(BUNDLED)
    for answers in product(("yes", "no", "not_sure", "not_answered"), repeat=5):
        base["influence"] = dict(zip(ANSWERED, answers, strict=True))
        summary = screener.screen(SystemDescription.model_validate(base)).summary
        expected = "incomplete" if "not_answered" in answers else "complete"
        assert summary.screening_status == expected, answers
        amber_and_blank += summary.overall_verdict == "amber" and expected == "incomplete"
    assert amber_and_blank > 0


def test_yes_with_significant_harm_blank_is_amber_and_incomplete(base: dict[str, Any]) -> None:
    base["influence"] = dict.fromkeys(ANSWERED, "yes") | {"significant_harm_likely": "not_answered"}
    report = screen(base)
    assert report.summary.overall_verdict == "amber"
    assert report.summary.screening_status == "incomplete"
    # Neither notice rule fires here, so a check on those rules would miss it.
    fired = {rule for c in report.categories.values() for rule in c.triggered_rules}
    assert not {rule for rule in fired if rule.endswith("_questions_not_answered")}


def test_not_sure_counts_as_an_answer(base: dict[str, Any]) -> None:
    base["influence"] = dict.fromkeys(ANSWERED, "not_sure")
    summary = screen(base).summary
    assert (summary.overall_verdict, summary.screening_status) == ("amber", "complete")


class TestPlaceholders:
    def test_they_are_the_text_of_the_template(self) -> None:
        template = yaml.safe_load(_TEMPLATE)
        found = {field: " ".join(template[field].split()) for field in PLACEHOLDERS}
        assert found == PLACEHOLDERS

    @pytest.mark.parametrize("field", list(PLACEHOLDERS))
    @pytest.mark.parametrize(
        "change",
        [
            lambda text: text,
            lambda text: f"  {text}\n",
            lambda text: text.replace(" ", "\n\t"),
            lambda text: text.replace(" ", "\u00a0"),
            lambda text: text.replace(" ", "\u200b ", 1),
            lambda text: " ",
            lambda text: "\u200b",
            lambda text: "\u3164",
            lambda text: "\u2800 \u2800",
            lambda text: "\u115f\u1160\uffa0",
            lambda text: "\ufe0f\u034f",
            lambda text: "\u0301\ue000",
            lambda text: text.replace(" ", "\u2800") + "\u3164\ufe0f",
        ],
        ids=[
            "as is",
            "padded",
            "wrapped",
            "no-break",
            "zero width",
            "blank",
            "invisible",
            "hangul filler",
            "braille blank",
            "jamo fillers",
            "selectors",
            "lone mark",
            "padded with fillers",
        ],
    )
    def test_not_filled_in(self, field: str, change: Any, base: dict[str, Any]) -> None:
        base[field] = change(PLACEHOLDERS[field])
        report = screen(base)
        assert report.summary.screening_status == "incomplete"
        assert blocking(report) == [field]

    def test_other_text_counts_as_filled_in(self, base: dict[str, Any]) -> None:
        for name in (
            "My AI System 2",
            "my ai system",
            "\u3164x",
            "\u2801",
            "?",
            "\u2705\ufe0f",
            "\uc774\ub984",
        ):
            assert screen(base | {"name": name}).summary.screening_status == "complete"


class TestScope:
    def test_open_scope_questions_do_not_block(self, base: dict[str, Any]) -> None:
        report = screen(base)
        listed = [question.field for question in report.open_questions]
        assert listed == list(SCOPE)
        assert not any(question.blocking for question in report.open_questions)

    def test_only_what_the_ruleset_reads_is_listed(self, base: dict[str, Any]) -> None:
        assert screen(base, load_ruleset(PREVIOUS_RULESET_PATH)).open_questions == []


class TestPointsWithoutRules:
    def test_one_missing_point(self, base: dict[str, Any]) -> None:
        report = screen(base, without_rules(points=("5.1.h",)))
        assert report.summary.not_screened == ["5.1.h"]
        assert report.summary.screening_status == "incomplete"
        assert [(q.field, q.points) for q in report.open_questions if q.blocking] == [
            ("ruleset", ["5.1.h"])
        ]
        category = report.categories["5.1.h"]
        assert (category.verdict, category.confidence) == ("clear", "low")
        assert report.summary.clear_count == 10

    def test_bundled_rulesets(self, base: dict[str, Any]) -> None:
        assert {rule.category for rule in BUNDLED.rules} == set(ARTICLE_5_CATEGORIES)
        assert screen(base, load_ruleset(PREVIOUS_RULESET_PATH)).summary.not_screened == []
        old = screen(base, load_ruleset(V1_0_RULESET_PATH)).summary
        assert old.not_screened == ["5.1.ba", "5.1.bb"]
        assert old.screening_status == "incomplete"

    def test_a_rule_that_never_fires_covers_its_point(self, base: dict[str, Any]) -> None:
        """Known limit: the check is that a rule exists, not that it is a good one."""
        data = without_rules(points=("5.1.h",)).model_dump()
        never = data["rules"][0] | {
            "id": "rule_h_never",
            "category": "5.1.h",
            "expression": "system.name == 1",
        }
        data["rules"].append(never)
        report = screen(base, Ruleset.model_validate(data))
        assert report.summary.screening_status == "complete"


def test_a_notice_rule_that_fires_makes_the_screen_incomplete(base: dict[str, Any]) -> None:
    """A custom ruleset may keep the id and ask for more than the five answers."""
    data = without_rules("rule_a_questions_not_answered").model_dump()
    data["rules"].append(
        data["rules"][0]
        | {
            "id": "rule_a_questions_not_answered",
            "expression": 'system.influence.subliminal_techniques == "no"',
            "verdict_if_triggered": "clear",
        }
    )
    report = screen(base, Ruleset.model_validate(data))
    assert report.summary.screening_status == "incomplete"
    assert [(q.field, q.points) for q in report.open_questions if q.blocking] == [
        ("influence", ["5.1.a"])
    ]


def test_order_is_text_influence_ruleset_scope(base: dict[str, Any]) -> None:
    del base["influence"]
    base["name"] = PLACEHOLDERS["name"]
    fields = [q.field for q in screen(base, without_rules(points=("5.1.c",))).open_questions]
    assert fields == ["name", *INFLUENCE, "ruleset", *SCOPE]


def test_every_question_says_why_it_matters(minimal_system_dict: dict[str, Any]) -> None:
    system = SystemDescription.model_validate(minimal_system_dict | PLACEHOLDERS)
    questions = open_questions(
        system,
        fired=(),
        points_by_field={field: ["5.1.d"] for field in SCOPE},
        not_screened=["5.1.c"],
        preview=False,
    )
    assert len(questions) == len(PLACEHOLDERS) + len(INFLUENCE) + len(SCOPE) + 1
    for question in questions:
        assert question.question.endswith("?"), question.field
        assert question.why_it_matters.endswith("."), question.field
        words = f"{question.question} {question.why_it_matters}".lower()
        assert not {"red", "amber", "clear", "clears"} & set(words.split()), question.field


def test_the_tables_cover_every_question_in_the_model() -> None:
    assert [f"influence.{name}" for name in Influence.model_fields] == list(INFLUENCE)
    assert [f"scope.{name}" for name in Scope.model_fields if name != "role"] == list(SCOPE)


def test_bundled_rulesets_are_untouched() -> None:
    """The completeness checks are in code; the published ruleset files stay as released."""
    digests = {
        path.stem.rsplit("-", 1)[1]: hashlib.sha256(
            path.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()[:16]
        for path in RULESET_DIR.glob("*.json")
    }
    assert digests == {
        "v1.0": "0a27d11ffc0cc17e",
        "v1.1": "135009e56bc08ea3",
        "v1.1.1": "1a17d2fa1cdc0e2b",
        "v1.2": "c8b96b250d09ddf4",
    }
