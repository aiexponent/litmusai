"""The portfolio report: its counts must match its files, and its schema."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from importlib.resources import files
from typing import Any

import jsonschema
import pytest
from pydantic import ValidationError

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.engine.screener import Screener
from litmusai.models import (
    FailedFile,
    FileError,
    PortfolioCounts,
    PortfolioReport,
    ScreenedFile,
    SystemDescription,
)
from litmusai.rulesets import load_ruleset


@pytest.fixture
def portfolio(minimal_system_dict: dict[str, Any], fixed_timestamp: datetime) -> dict[str, Any]:
    """An incomplete clear screen, an incomplete amber one and a file that failed."""
    screener = Screener(load_ruleset(DEFAULT_RULESET_PATH))
    clear = SystemDescription.model_validate(minimal_system_dict)
    minimal_system_dict["outputs"]["individual_scores"] = True
    amber = SystemDescription.model_validate(minimal_system_dict)
    entries = [
        ScreenedFile(path="a.yaml", report=screener.screen(clear)),
        ScreenedFile(path="b.yaml", report=screener.screen(amber)),
        FailedFile(path="c.yaml", error=FileError(message="not valid YAML", fix="correct it.")),
    ]
    report = PortfolioReport(
        litmusai_version="1.3.0",
        generated_at=fixed_timestamp,
        ruleset=screener.provenance(),
        counts=PortfolioCounts.of(entries),
        files=entries,
    )
    return report.model_dump(mode="json")


def test_shape(portfolio: dict[str, Any]) -> None:
    schema = files("litmusai") / "_data" / "schemas" / "portfolio-report.schema.json"
    jsonschema.validate(portfolio, json.loads(schema.read_text(encoding="utf-8")))
    assert PortfolioReport.model_validate_json(json.dumps(portfolio))
    assert portfolio["counts"] == {
        "total": 3, "screened": 2, "errors": 1, "red": 0, "amber": 1, "clear": 1,
        "complete": 0, "incomplete": 2,
    }  # fmt: skip
    assert [sorted(entry) for entry in portfolio["files"]] == [
        ["path", "report", "status"],
        ["path", "report", "status"],
        ["error", "path", "status"],
    ]


Edit = Callable[[dict[str, Any]], object]
EDITS: dict[str, Edit] = {
    "count": lambda p: p["counts"].update(errors=0),
    "clear count": lambda p: p["counts"].update(clear=2),
    "complete count": lambda p: p["counts"].update(complete=1, incomplete=1),
    "file left out": lambda p: p["files"].pop(),
    "both parts": lambda p: p["files"][0].update(error=p["files"][2]["error"]),
    "neither part": lambda p: p["files"][2].pop("error"),
    "wrong status": lambda p: p["files"][2].update(status="screened"),
    "unknown version": lambda p: p.update(portfolio_version="2.0"),
}


@pytest.mark.parametrize("edit", EDITS.values(), ids=EDITS.keys())
def test_an_edited_portfolio_is_refused(edit: Edit, portfolio: dict[str, Any]) -> None:
    edit(portfolio)
    with pytest.raises(ValidationError):
        PortfolioReport.model_validate(portfolio)
