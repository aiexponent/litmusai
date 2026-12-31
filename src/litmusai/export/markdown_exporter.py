"""Markdown export for screening reports."""

from __future__ import annotations

import re

from litmusai.engine.completeness import FACTS
from litmusai.models.report import CategoryResult, DeclaredFact, OpenQuestion, ScreeningReport
from litmusai.status import (
    FACTS_NOTE,
    Needed,
    count_line,
    lacks_facts,
    not_screened,
    not_screened_line,
    optional_answers,
    point_verdict,
    results_title,
    status_block,
    status_sentence,
    still_needed,
    verdict_lines,
)
from litmusai.wording import plain, ruleset_origin, stored_label, unchecked_signature_note

# What could end a table cell, or start a tag, an entity, a link, a heading, a
# quote or emphasis. An underscore inside a word, as in a field name, is harmless.
_MARKUP = re.compile(r"[\\`*\[\]<>|#~]|&(?=#?\w+;)|(?<![^\W_])_|_(?![^\W_])|:(?=//)|(?<=www)\.")
# GitHub turns @name, #1 and GH-1 into mentions and links after it has removed any
# backslash, so a zero-width space has to stand between the two parts.
_REFERENCE = re.compile(r"@|#|\bGH-(?=\d)", re.IGNORECASE)
_LIST_START = re.compile(r"^(\d*)([-+=.)])")


def _text(value: object) -> str:
    """A value from the report: one line, shown as written."""
    text = _LIST_START.sub(r"\1\\\2", _MARKUP.sub(r"\\\g<0>", plain(value)))
    return _REFERENCE.sub("\\g<0>\u200b", text)


def _bullets(items: list[str]) -> list[str]:
    return [*(f"- {item}" for item in items), ""]


def _fact(fact: DeclaredFact) -> str:
    if isinstance(fact.value, bool):
        value = str(fact.value).lower()
    else:
        value = ", ".join(fact.value) if isinstance(fact.value, list) else fact.value
    return _text(f"{fact.field}: {value}")


def _question(question: OpenQuestion) -> str:
    return _text(f"{question.field}: {question.question} {question.why_it_matters}")


def _needed(item: Needed) -> str:
    text = f"{_text(item.field)}: {item.state}. "
    if item.question is not None:
        return text + f"{_text(item.question.question)} {_text(item.question.why_it_matters)}"
    names = (fact.removeprefix(f"{item.field}.") for fact in FACTS[item.field])
    return text + _text(f"They are: {', '.join(names)}.")


def _top(report: ScreeningReport) -> list[str]:
    verdict, *notes = verdict_lines(report)
    stored = report.model_dump(mode="json")
    provenance = report.ruleset_provenance
    facts = [f"**Ruleset:** {_text(stored_label(stored))}"]
    if provenance.source is not None:
        origin = ruleset_origin(
            provenance.source, provenance.path or "path not recorded", report.litmusai_version
        )
        facts.append(f"**Ruleset source:** {_text(origin)}")
    if report.declaration_path is not None:
        facts.append(f"**Declaration:** {_text(report.declaration_path)}")
    facts += [
        f"**Generated:** {stored['generated_at']}",
        f"**Input hash:** `{report.input_hash_sha256}`",
    ]
    note = unchecked_signature_note(stored)
    return [
        f"# LitmusAI Screening Report: {_text(report.system.name)}",
        "",
        f"**{status_sentence(report)}**",
        "",
        f"**{verdict}**",
        *(line.strip() for line in notes),
        "",
        *_bullets(facts),
        *([_text(note), ""] if note else []),
    ]


def _what_is_open(report: ScreeningReport) -> list[str]:
    """What the screening status rests on. Empty for a report that did not record it."""
    status = report.summary.screening_status
    if status is None:
        return []
    lines = ["## What the status rests on", ""]
    if status == "preview":
        for line in status_block(report)[1:]:
            title, _, names = line.strip().partition("Inferred from your text: ")
            if names and not title and report.inferred_facts:
                lines += ["Inferred from your text:", ""]
                lines += _bullets([_fact(fact) for fact in report.inferred_facts])
            else:
                lines += [_text(line), ""]
        return lines

    missing = still_needed(report)
    points = not_screened(report)
    if missing:
        lines += ["Still needed:", ""]
        lines += _bullets([_needed(item) for item in missing])
        if lacks_facts(report):
            lines += [FACTS_NOTE, ""]
        lines += ["Fill these in, then screen again.", ""]
    if points:
        lines += [not_screened_line(points).strip(), ""]
        lines += ["Use a ruleset that covers all ten points, then screen again.", ""]
    if status == "complete":
        lines += [status_block(report)[1].strip(), ""]

    optional = optional_answers(report)
    if optional:
        lines += [
            "Also open. An answer can change a verdict:"
            if status == "incomplete"
            else f"Open questions: {len(optional)}. They do not block this status, but an answer "
            "can change a verdict:",
            "",
            *_bullets([_question(question) for question in optional]),
        ]
    return lines


def _table(report: ScreeningReport) -> list[str]:
    lines = [
        f"## {results_title(report)}",
        "",
        "| Category | Verdict | Confidence | Rules Triggered |",
        "|---|---|---|---|",
    ]
    for point, category in report.categories.items():
        cells = (
            f"{point} {_text(category.label)}",
            point_verdict(report, point),
            category.confidence,
            _text(", ".join(category.triggered_rules)) or "-",
        )
        lines.append(f"| {' | '.join(cells)} |")
    return [*lines, "", count_line(report), ""]


def _next_steps(
    report: ScreeningReport, category: CategoryResult, questions: list[OpenQuestion]
) -> list[str]:
    preview = report.summary.screening_status == "preview"
    steps = []
    facts = ", ".join(fact.field for fact in category.declared_facts)
    if facts:
        kind = "facts, inferred from the text," if preview else "declared facts"
        steps.append(_text(f"Confirm these {kind} with the system owner: {facts}."))
    fields = ", ".join(question.field for question in questions)
    if fields and preview:
        steps.append(
            _text(f"Run litmus init, answer these in system.yaml, then screen that file: {fields}.")
        )
    elif fields:
        steps.append(_text(f"Answer in the declaration, then screen again: {fields}."))
    return steps + [_text(step) for step in category.remediation]


def _flagged(report: ScreeningReport, point: str, category: CategoryResult) -> list[str]:
    """Everything the report holds about one amber or red point. Parts without data are left out."""
    preview = report.summary.screening_status == "preview"
    questions = [question for question in report.open_questions if point in question.points]
    citations = dict.fromkeys(
        _text(f"{c.article}, {c.recital}" if c.recital else c.article)
        for c in category.regulation_citations
    )
    parts = {
        "Rules triggered": [_text(rule) for rule in category.triggered_rules],
        "Citations": list(citations),
        "Inferred facts" if preview else "Declared facts": [
            _fact(fact) for fact in category.declared_facts
        ],
        "Open questions": [_question(question) for question in questions],
        "Next steps": _next_steps(report, category, questions),
    }
    lines = [
        f"### {point} {_text(category.label)}: {category.verdict.upper()}",
        "",
        _text(category.rationale),
        "",
    ]
    for title, items in parts.items():
        if items:
            lines += [f"**{title}**", "", *_bullets(items)]
    return lines


def to_markdown(report: ScreeningReport) -> str:
    lines = [*_top(report), *_what_is_open(report), *_table(report)]
    flagged = {p: c for p, c in report.categories.items() if c.verdict != "clear"}
    if flagged:
        lines += ["## Amber and red points", ""]
        for point, category in flagged.items():
            lines += _flagged(report, point, category)
    if report.disclaimers:
        lines += ["## Disclaimers", "", *_bullets([_text(line) for line in report.disclaimers])]
    lines += ["---", "", "*Generated by LitmusAI. Not legal advice. Not a notified body.*", ""]
    return "\n".join(lines)
