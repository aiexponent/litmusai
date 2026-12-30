"""How a report's screening status and verdict read, in every output.

A clear verdict from a screen that is not complete is not a pass. Every output
takes its words from here, so none can show one without the other. The lines
are plain text: an output escapes them for its own format.
"""

from __future__ import annotations

from litmusai.categories import ARTICLE_5_CATEGORIES
from litmusai.engine.completeness import PLACEHOLDERS, RULESET_FIELD
from litmusai.models.report import DeclaredFact, OpenQuestion, ScreeningReport
from litmusai.wording import plain

# What a clear result carries, by status. Nothing for a complete screen, or for a
# report from before 1.3: the "not recorded" sentence stands above those.
_MARK = {"incomplete": "incomplete", "preview": "preview"}


def not_screened(report: ScreeningReport) -> list[str]:
    """The points the ruleset had no rules for."""
    if report.report_version == "1.3":
        return report.summary.not_screened
    # Before 1.3 only the rationale says so.
    return [
        point
        for point, category in report.categories.items()
        if category.rationale.endswith("was not screened.")
    ]


def missing_answers(report: ScreeningReport) -> list[OpenQuestion]:
    """The questions the declaration must answer before the screen is complete."""
    return [q for q in report.open_questions if q.blocking and q.field != RULESET_FIELD]


def _optional_answers(report: ScreeningReport) -> list[OpenQuestion]:
    return [q for q in report.open_questions if not q.blocking and q.field != RULESET_FIELD]


# ── Status ──


def status_sentence(report: ScreeningReport) -> str:
    match report.summary.screening_status:
        case "complete":
            return "Screening status: COMPLETE"
        case "incomplete":
            return "Screening status: INCOMPLETE. This is not a pass."
        case "preview":
            return "Screening status: PREVIEW. This is not a pass. Do not use it as a gate."
        case None:
            return (
                f"Screening status: NOT RECORDED. Report version {report.report_version} did not "
                "record completeness. Do not read a CLEAR as a complete screen."
            )


def _state(report: ScreeningReport, question: OpenQuestion) -> str:
    if question.field in PLACEHOLDERS and plain(getattr(report.system, question.field)):
        return "still has the litmus init placeholder text"
    return "not answered"


def _fact(fact: DeclaredFact) -> str:
    if isinstance(fact.value, list):
        return f"{fact.field} ({', '.join(fact.value)})"
    return fact.field


def _complete_block(report: ScreeningReport) -> list[str]:
    lines = ["  The required answers are present. LitmusAI did not check that they are true."]
    still_open = _optional_answers(report)
    if still_open:
        lines.append(
            f"  Open questions: {len(still_open)}. They do not block this status, "
            "but an answer can change a verdict:"
        )
        lines += [f"    {q.field}" for q in still_open]
    return lines


def _incomplete_block(report: ScreeningReport, selection_saved: bool) -> list[str]:
    lines = []
    missing = missing_answers(report)
    if missing:
        lines.append("  The verdict below rests on partial answers. Still needed:")
        lines += [f"    {q.field}: {_state(report, q)}" for q in missing]
        lines.append("  Fill these in, then screen again.")
    points = not_screened(report)
    if points:
        lines.append(_not_screened_line(points))
        lines.append("  Use a ruleset that covers all ten points, then screen again.")
        source = report.ruleset_provenance.source
        if source == "explicit":
            lines.append("  To use the bundled ruleset, leave out --ruleset.")
        if source == "saved" or (source == "explicit" and selection_saved):
            lines.append("  To go back to the bundled ruleset: litmus use-ruleset --reset")
    still_open = _optional_answers(report)
    if still_open:
        lines.append("  Also open. An answer can change a verdict:")
        lines += [f"    {q.field}" for q in still_open]
    return lines


def _preview_block(report: ScreeningReport) -> list[str]:
    facts = ", ".join(_fact(fact) for fact in report.inferred_facts)
    inferred = facts or "nothing. No keyword matched, so a CLEAR here tells you very little."
    lines = [
        '  Matches English keywords only. A denial such as "does not infer emotions" '
        "is not understood.",
        f"  Inferred from your text: {inferred}",
        "  Check these facts. For a full screen, run litmus init and fill in system.yaml.",
    ]
    points = not_screened(report)
    if points:
        lines.append(_not_screened_line(points))
    return lines


def _not_screened_line(points: list[str]) -> str:
    return f"  Not screened: {', '.join(points)}. The ruleset has no rules for them."


def status_block(report: ScreeningReport, *, selection_saved: bool = False) -> list[str]:
    """The status sentence and what it rests on."""
    lines = [status_sentence(report)]
    match report.summary.screening_status:
        case "complete":
            lines += _complete_block(report)
        case "incomplete":
            lines += _incomplete_block(report, selection_saved)
        case "preview":
            lines += _preview_block(report)
    return lines


def quiet_status(report: ScreeningReport) -> str | None:
    """One line for --quiet, or None for a complete screen."""
    status = report.summary.screening_status
    if status == "complete":
        return None
    parts = [status_sentence(report)]
    missing = missing_answers(report)
    if missing:
        parts.append(f"Needed: {', '.join(q.field for q in missing)}.")
    points = not_screened(report)
    if points:
        parts.append(f"Not screened: {', '.join(points)}.")
    return " ".join(parts)


# ── Verdict ──


def _qualifier(report: ScreeningReport) -> str:
    match report.summary.screening_status:
        case "complete":
            return ""
        case "preview":
            return " in preview"
        case None:
            return ", completeness not recorded"
        case "incomplete":
            parts = ["partial answers"] if missing_answers(report) else []
            points = not_screened(report)
            if points:
                total = len(ARTICLE_5_CATEGORIES)
                parts.append(f"{total - len(points)} of {total} points screened")
            return f" on {', '.join(parts)}"


def verdict_lines(report: ScreeningReport) -> list[str]:
    """The overall verdict and the sentence that belongs to it."""
    verdict = report.summary.overall_verdict
    line = f"Overall verdict: {verdict.upper()}{_qualifier(report)}"
    if verdict != "clear":
        return [line, "Requires legal review before deployment."]
    status = report.summary.screening_status
    if status == "complete":
        return [
            line,
            "  No rule gave red or amber on the declared facts. This is not legal clearance.",
        ]
    return [line if status is None else f"{line} (not a pass)"]


def point_verdict(report: ScreeningReport, point: str) -> str:
    """The verdict of one point, for a table cell or a line."""
    if point in not_screened(report):
        return "NOT SCREENED"
    verdict = report.categories[point].verdict
    mark = _MARK.get(report.summary.screening_status or "")
    return f"CLEAR ({mark})" if verdict == "clear" and mark else verdict.upper()


def system_verdict(report: ScreeningReport) -> str:
    """The overall verdict for a table with one row per system."""
    verdict = report.summary.overall_verdict.upper()
    complete = report.summary.screening_status == "complete"
    return verdict if complete or verdict != "CLEAR" else f"{verdict} (not a pass)"


def count_line(report: ScreeningReport) -> str:
    summary = report.summary
    points = len(not_screened(report))
    clear = summary.clear_count - points
    line = f"Red: {summary.red_count} · Amber: {summary.amber_count} · Clear: {clear}"
    mark = _MARK.get(summary.screening_status or "")
    if mark:
        line += f" ({mark}, not a pass)"
    return f"{line} · Not screened: {points}" if points else line


def results_title(report: ScreeningReport) -> str:
    title = "Article 5 Screening Results"
    mark = _MARK.get(report.summary.screening_status or "")
    return f"{title}: {mark.upper()}, not a pass" if mark else title
