"""Loading a saved screening report, versions 1.0 to 1.3."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, get_args

from pydantic import ValidationError

from litmusai.errors import InputError, ReportError, validation_details
from litmusai.files import read_json
from litmusai.models.report import ReportVersion, ScreeningReport

_VERSIONS: tuple[str, ...] = get_args(ReportVersion)
_FIX = "pass a JSON report written by litmus screen."


@dataclass(frozen=True, slots=True)
class LoadedReport:
    report: ScreeningReport
    # The file as written. Loading fills in defaults for fields an older report
    # never had, so hashes and JSON copies are made from this.
    data: dict[str, Any]


def load_report(path: Path) -> LoadedReport:
    """Read and check a report. ReportError on any failure."""
    try:
        data = read_json(path)
    except InputError as exc:
        raise ReportError(exc.context, exc.problem, exc.fix) from exc

    context = f"in report {path}"
    version = data.get("report_version")
    if version not in _VERSIONS:
        found = f"report_version is {version!r}" if version is not None else "it has no version"
        raise ReportError(
            context,
            f"this is not a LitmusAI report of version {_VERSIONS[0]} to {_VERSIONS[-1]}: {found}",
            _FIX,
        )
    try:
        return LoadedReport(ScreeningReport.model_validate(data), data)
    except ValidationError as exc:
        raise ReportError(
            context, "the report is not valid", _FIX, validation_details(exc)
        ) from exc
