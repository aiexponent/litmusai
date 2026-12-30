"""Loading a system declaration (system.yaml)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from litmusai.errors import InputError, validation_details
from litmusai.files import read_text
from litmusai.models.system import SystemDescription

# PyYAML raises these, besides YAMLError, for values it cannot convert: a date
# that does not exist, `!!int ""`, `!!bool maybe`, `!!timestamp x`.
_YAML_ERRORS = (
    yaml.YAMLError,
    ValueError,
    TypeError,
    LookupError,
    AttributeError,
    RecursionError,
)


def _yaml_problem(exc: Exception) -> str:
    """What PyYAML found and where, without its multi-line excerpt."""
    if isinstance(exc, yaml.MarkedYAMLError) and exc.problem:
        mark = exc.problem_mark
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        return f"not valid YAML: {exc.problem}{where}"
    return f"not valid YAML: {exc}"


def load_declaration(path: Path) -> SystemDescription:
    """Read and check a declaration. InputError on any failure."""
    context = f"reading {path}"
    text = read_text(path)
    try:
        raw = yaml.safe_load(text)
    except _YAML_ERRORS as exc:
        raise InputError(context, _yaml_problem(exc), "correct the file.") from exc
    if not isinstance(raw, dict):
        raise InputError(
            context,
            "the file does not hold a declaration",
            "run litmus init to write a template.",
        )
    try:
        return SystemDescription.model_validate(raw)
    except ValidationError as exc:
        raise InputError(
            context,
            "the declaration has fields that are missing or not valid",
            "correct the fields listed below.",
            validation_details(exc),
        ) from exc
