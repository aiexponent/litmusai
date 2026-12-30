"""SARIF 2.1.0 export for screening reports (FR-29).

Code scanning shows every result as an alert, so only amber and red points are
results, plus one warning when the screen is not complete: an empty list would
read as a pass. The verdicts of all points are in the run properties.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from litmusai.models.report import ScreeningReport
from litmusai.status import missing_answers, not_screened
from litmusai.wording import plain, stored_label

_LEVELS = {"red": "error", "amber": "warning"}
# Each message is read on its own, away from the report's status.
_PREFIX = {"incomplete": "Screening incomplete. ", "preview": "Preview only. "}
_STATUS_RULE = "litmusai/screening-status"
_HELP_URI = "https://aiexponent.com/eu-ai-act/article-5"


def _rule(rule_id: str, name: str, description: str) -> dict[str, Any]:
    return {
        "id": rule_id,
        "name": name,
        "shortDescription": {"text": description},
        "helpUri": _HELP_URI,
    }


def _result(
    rule_id: str, level: str, message: str, path: str | None, line: int | None
) -> dict[str, Any]:
    # "[a](b)" in a message is a link; no text of our own has one.
    text = message.replace("](", "] (")
    result: dict[str, Any] = {"ruleId": rule_id, "level": level, "message": {"text": text}}
    if path is not None:
        location = {
            "artifactLocation": {"uri": quote(path, safe="/")},
            "region": {"startLine": line or 1},
        }
        result["locations"] = [{"physicalLocation": location}]
    return result


def _status_message(report: ScreeningReport) -> str | None:
    """What the status warning says, or None for a complete screen."""
    match report.summary.screening_status:
        case "complete":
            return None
        case "preview":
            return (
                "Preview only. This is not a pass. Do not use it as a gate. For a full screen, "
                "fill in system.yaml and run litmus screen."
            )
        case None:
            return (
                f"Screening status not recorded. Report version {report.report_version} did not "
                "record completeness. Screen again with LitmusAI 1.3.0 or later."
            )
        case "incomplete":
            parts = ["Screening incomplete. This is not a pass."]
            fields = [question.field for question in missing_answers(report)]
            if fields:
                parts.append(f"Still needed: {', '.join(fields)}.")
            points = not_screened(report)
            if points:
                parts.append(
                    f"Not screened, because the ruleset has no rules for them: {', '.join(points)}."
                )
            return plain(" ".join(parts))


def to_sarif(report: ScreeningReport, source_path: str | None = None) -> dict[str, Any]:
    """The report as SARIF. `source_path` takes the place of the report's declaration path."""
    path = source_path or report.declaration_path
    status = report.summary.screening_status or "not_recorded"
    rules = []
    results = []
    for point, category in report.categories.items():
        rule_id = f"litmusai/{point}"
        rules.append(_rule(rule_id, plain(category.label), f"Article {point} screening"))
        if category.verdict == "clear":
            continue
        message = _PREFIX.get(status, "") + plain(category.rationale)
        level = _LEVELS[category.verdict]
        result = _result(rule_id, level, message, path, category.declaration_line)
        result["properties"] = {
            "verdict": category.verdict,
            "confidence": category.confidence,
            "triggered_rules": category.triggered_rules,
        }
        results.append(result)

    status_message = _status_message(report)
    if status_message is not None:
        rules.append(_rule(_STATUS_RULE, "Screening status", "Screening is not complete"))
        line = next((q.declaration_line for q in report.open_questions if q.blocking), None)
        results.append(_result(_STATUS_RULE, "warning", status_message, path, line))

    return {
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/sarif-2.1/schema/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "LitmusAI",
                        "version": report.litmusai_version,
                        "informationUri": "https://aiexponent.com/products/litmusai",
                        "rules": rules,
                        "properties": {
                            "ruleset_version": report.ruleset_version,
                            "ruleset_provenance": stored_label(report.model_dump(mode="json")),
                        },
                    }
                },
                "results": results,
                "properties": {
                    "screening_status": status,
                    "overall_verdict": report.summary.overall_verdict,
                    "category_verdicts": {p: c.verdict for p, c in report.categories.items()},
                    "not_screened": not_screened(report),
                    "input_hash_sha256": report.input_hash_sha256,
                    "disclaimers": report.disclaimers,
                },
            }
        ],
    }
