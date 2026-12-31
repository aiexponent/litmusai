"""A rule that cannot be evaluated is found when the ruleset loads, not while screening."""

from __future__ import annotations

import itertools
import json
import types
from datetime import date
from pathlib import Path
from typing import Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel, ValidationError

from litmusai.categories import RULESET_DIR
from litmusai.engine.expression import ExpressionError, check, evaluate, field_paths
from litmusai.engine.screener import Screener
from litmusai.errors import RuleEvaluationError
from litmusai.models import Rule, Ruleset, SystemDescription
from litmusai.models.ruleset import _PROBES

SIGNED_FIXTURE = Path(__file__).parents[1] / "fixtures" / "rulesets" / "acme-corp-signed-v1.0.json"


@pytest.mark.parametrize("operator", ["==", "!="])
@pytest.mark.parametrize(
    "field", ["influence.exploits_vulnerability", "scope.remote_identification"]
)
@pytest.mark.parametrize("value", ["true", "false"])
def test_a_text_answer_against_true_or_false_is_refused(
    field: str, operator: str, value: str
) -> None:
    for expression in (
        f"system.{field} {operator} {value}",
        f"system.inputs.biometric == true and ({value} {operator} (system.{field}))",
    ):
        with pytest.raises(ValidationError, match="holds a text answer") as caught:
            Ruleset.model_validate(ruleset_with("system.inputs.biometric", expression))
        assert f"rule rule_1: 'system.{field}'" in str(caught.value)
    Ruleset.model_validate(ruleset_with(f'(system.{field} {operator} "yes") == {value}'))


def ruleset_with(*expressions: str) -> dict[str, Any]:
    return {
        "ruleset_version": "test",
        "regulation": "Regulation (EU) 2024/1689",
        "effective_date": "2025-02-02",
        "rules": [
            {
                "id": f"rule_{i}",
                "category": "5.1.f",
                "version": "v1",
                "description": "test",
                "expression": expression,
                "verdict_if_triggered": "red",
                "reviewed_by": "test",
                "reviewed_date": "2026-01-01",
            }
            for i, expression in enumerate(expressions)
        ],
    }


@pytest.mark.parametrize(
    "path", [*sorted(RULESET_DIR.glob("*.json")), SIGNED_FIXTURE], ids=lambda p: p.stem
)
def test_shipped_rulesets_pass(path: Path) -> None:
    ruleset = Ruleset.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for rule in ruleset.rules:
        for probe in _PROBES:
            assert isinstance(evaluate(rule.expression, probe), bool)


@pytest.mark.parametrize(
    ("expression", "reason"),
    [
        ("system.inputs.biometric ==", "Unexpected end"),
        ("system.inputs.biometrics == true", "'biometrics' not found"),
        # `and` and `or` would never reach the right-hand side of these two.
        ("system.inputs.biometric == true and system.inputs.typo == true", "'typo' not found"),
        ("true or system.scope.typo", "'typo' not found"),
        ("not (false and system.typo)", "'typo' not found"),
        ('"x" in system.purpose', "requires a list"),
        ('"x" in system.inputs', "block of fields"),
        ('contains(system.mitigations, "x")', "two string arguments"),
        ('contains(system.deployer, system.mitigations) == "x"', "two string arguments"),
        ('contains(system.metadata.last_reviewed, "2")', "two string arguments"),
        ("contains(system.purpose)", "two string arguments"),
        ('system.inputs == "x"', "block of fields"),
        ("system", "block of fields"),
        ('has_jurisdiction(system.inputs, "EU")', "must be 'system'"),
        ('targets_population(system.subject_population, "minors")', "must be 'system'"),
        ("has_jurisdiction(system)", "two arguments"),
        ("has_jurisdiction()", "must be 'system'"),
        ("has_jurisdiction(system, system.deployer)", "jurisdiction_string"),
        ("not " * 5000 + "true", "nested too deeply"),
        ("(" * 5000 + "true" + ")" * 5000, "nested too deeply"),
    ],
)
def test_broken_rules_are_rejected_and_named(expression: str, reason: str) -> None:
    with pytest.raises(ValidationError) as caught:
        Ruleset.model_validate(ruleset_with("true", expression))
    message = str(caught.value)
    assert "rule rule_1: " in message
    assert "rule rule_0" not in message
    assert reason in message


def test_every_broken_rule_is_listed() -> None:
    with pytest.raises(ValidationError) as caught:
        Ruleset.model_validate(ruleset_with("system.a", "true", "system.b"))
    assert "rule rule_0: " in str(caught.value)
    assert "rule rule_2: " in str(caught.value)


@pytest.mark.parametrize("function", ["contains", "starts_with"])
def test_empty_text_fields_do_not_match_and_do_not_fail(
    function: str, minimal_system_dict: dict[str, Any]
) -> None:
    expression = f"{function}(system.deployer, system.inputs.other)"
    ruleset = Ruleset.model_validate(ruleset_with(expression))
    for deployer, other in itertools.product((None, "ab"), (None, "a")):
        minimal_system_dict["deployer"] = deployer
        minimal_system_dict["inputs"]["other"] = other
        report = Screener(ruleset).screen(SystemDescription(**minimal_system_dict))
        expected = "red" if deployer and other else "clear"
        assert report.categories["5.1.f"].verdict == expected


def test_wrong_type_is_an_error_even_beside_an_empty_field() -> None:
    with pytest.raises(ExpressionError):
        evaluate("contains(system.a, system.b)", {"system": {"a": None, "b": 3}})


def test_deep_nesting_is_an_expression_error_in_evaluate() -> None:
    with pytest.raises(ExpressionError, match="nested too deeply"):
        evaluate("not " * 5000 + "true", {"system": {}})


def test_check_accepts_a_rule_that_is_false_everywhere() -> None:
    check('system.influence.exploits_vulnerability == "yes"', _PROBES)


def _optional_fields(model: type[BaseModel], prefix: str = "") -> set[str]:
    found: set[str] = set()
    for name, field in model.model_fields.items():
        annotation = field.annotation
        if get_origin(annotation) in (Union, types.UnionType) and type(None) in get_args(
            annotation
        ):
            found.add(prefix + name)
        elif isinstance(annotation, type) and issubclass(annotation, BaseModel):
            found |= _optional_fields(annotation, f"{prefix}{name}.")
    return found


def test_probes_cover_every_optional_field() -> None:
    """Fails when a new optional field is not filled in the second probe."""
    empty, filled = _PROBES
    optional = _optional_fields(SystemDescription)
    assert "metadata.last_reviewed" in optional
    for path in optional:
        assert evaluate(f"system.{path}", empty) is None, path
        assert evaluate(f"system.{path}", filled) is not None, path


def test_screener_names_the_rule_when_an_unchecked_ruleset_fails(
    minimal_system_dict: dict[str, Any],
) -> None:
    good = Ruleset.model_validate(ruleset_with("true"))
    broken = good.model_copy(
        update={"rules": [Rule(**{**good.rules[0].model_dump(), "expression": "system.nope"})]}
    )
    with pytest.raises(RuleEvaluationError) as caught:
        Screener(broken).screen(SystemDescription(**minimal_system_dict))
    assert caught.value.exit_code == 2
    assert "rule_0" in caught.value.lines()[0]


@pytest.mark.parametrize(
    ("expression", "fields"),
    [
        ("true", ()),
        ("system.a.b == true and not system.c or system.a.b", ("a.b", "c")),
        ('"x" in system.mitigations', ("mitigations",)),
        (
            'targets_population(system, "minors") and has_jurisdiction(system, "EU")',
            ("subject_population.categories", "deployment_jurisdictions"),
        ),
        ("contains(system.purpose, system.deployer)", ("purpose", "deployer")),
    ],
)
def test_field_paths(expression: str, fields: tuple[str, ...]) -> None:
    assert field_paths(expression) == fields


def test_a_date_field_can_be_compared() -> None:
    context = {"system": {"metadata": {"last_reviewed": date(2026, 1, 1)}}}
    check('system.metadata.last_reviewed == "x"', [context])
