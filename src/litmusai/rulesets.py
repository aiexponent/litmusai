"""Loading rulesets. Nothing else in the package opens a ruleset file."""

from __future__ import annotations

from pathlib import Path

from pydantic import ValidationError

from litmusai.errors import InputError, RulesetError, validation_details
from litmusai.files import read_json
from litmusai.models.ruleset import Ruleset


def load_ruleset(path: Path) -> Ruleset:
    """Read and check a ruleset file. RulesetError on any failure."""
    try:
        data = read_json(path)
    except InputError as exc:
        raise RulesetError(exc.context, exc.problem, exc.fix) from exc
    try:
        return Ruleset.model_validate(data)
    except ValidationError as exc:
        raise RulesetError(
            f"in ruleset {path}",
            "the ruleset is not valid",
            "correct the problems listed below, then run litmus verify-ruleset.",
            validation_details(exc),
        ) from exc
