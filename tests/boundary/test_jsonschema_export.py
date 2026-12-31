"""Boundary tests: exported JSON Schemas round-trip through jsonschema.validate.

Pinned to PRD §8.1 (schemas published in _data/schemas/) and FR-1.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from pydantic import BaseModel

from litmusai.models import PortfolioReport, Ruleset, ScreeningReport, SystemDescription

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "src" / "litmusai" / "_data" / "schemas"


def _load_schema(name: str) -> dict[str, Any]:
    path = SCHEMA_DIR / name
    assert path.exists(), f"Schema file missing: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


_SCHEMAS: dict[str, type[BaseModel]] = {
    "system-description.schema.json": SystemDescription,
    "screening-report.schema.json": ScreeningReport,
    "portfolio-report.schema.json": PortfolioReport,
    "ruleset.schema.json": Ruleset,
}


def _write_schemas() -> None:
    """Regenerate the committed schemas: python tests/boundary/test_jsonschema_export.py"""
    for filename, model in _SCHEMAS.items():
        text = json.dumps(model.model_json_schema(), indent=2) + "\n"
        (SCHEMA_DIR / filename).write_text(text, encoding="utf-8", newline="\n")


@pytest.mark.parametrize("filename", list(_SCHEMAS))
def test_committed_schema_matches_the_model(filename: str) -> None:
    assert _load_schema(filename) == _SCHEMAS[filename].model_json_schema(), (
        f"{filename} is out of date. Run: python tests/boundary/{Path(__file__).name}"
    )


class TestSystemDescriptionSchema:
    def test_schema_file_exists(self) -> None:
        assert (SCHEMA_DIR / "system-description.schema.json").exists()

    def test_minimal_valid_payload_validates(self, minimal_system_dict: dict[str, Any]) -> None:
        schema = _load_schema("system-description.schema.json")
        jsonschema.validate(instance=minimal_system_dict, schema=schema)

    def test_missing_required_field_fails_validation(
        self, minimal_system_dict: dict[str, Any]
    ) -> None:
        del minimal_system_dict["name"]
        schema = _load_schema("system-description.schema.json")
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(instance=minimal_system_dict, schema=schema)


class TestScreeningReportSchema:
    def test_schema_file_exists(self) -> None:
        assert (SCHEMA_DIR / "screening-report.schema.json").exists()


class TestRulesetSchema:
    def test_schema_file_exists(self) -> None:
        assert (SCHEMA_DIR / "ruleset.schema.json").exists()


if __name__ == "__main__":
    _write_schemas()
