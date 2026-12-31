"""Whether a screen is complete, and what is still open.

A screen is incomplete when a fact is not in the declaration, when an `influence`
question is unanswered, when `name`, `purpose` or `system_description` was never
filled in, or when the ruleset has no rules for one of the ten points. The checks
do not depend on the ruleset having a rule for them. Unanswered `scope` questions
are listed and do not count.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from pydantic import BaseModel

from litmusai.categories import ARTICLE_5_CATEGORIES
from litmusai.models.report import NOTICE_RULES, OpenQuestion, ScreeningStatus
from litmusai.models.system import (
    FACT_BLOCKS,
    SystemDescription,
    facts_not_given,
    fields_to_fill_in,
)

UNANSWERED = "not_answered"
RULESET_FIELD = "ruleset"

# field: (points, question, why it matters). No text says what an answer does to
# a verdict, so nobody is steered towards one.
_IDENTITY: dict[str, tuple[str, str]] = {
    "name": (
        "What is the system called?",
        "The field is not filled in, so the report does not identify a system.",
    ),
    "purpose": (
        "What does the system do?",
        "The field is not filled in, so a reader cannot check the answers against the purpose.",
    ),
    "system_description": (
        "What does it take in, what does it produce, and how is that used?",
        "The field is not filled in, so a reader cannot check the answers against the system.",
    ),
}
INFLUENCE: dict[str, tuple[list[str], str, str]] = {
    "influence.subliminal_techniques": (
        ["5.1.a"],
        "Does it use stimuli people cannot consciously perceive?",
        "Point (a) covers subliminal techniques.",
    ),
    "influence.manipulative_or_deceptive_techniques": (
        ["5.1.a"],
        "Does it use manipulative or deceptive techniques, intended or not?",
        "Point (a) covers manipulative and deceptive techniques.",
    ),
    "influence.exploits_vulnerability": (
        ["5.1.b"],
        "Does it exploit a vulnerability due to age, disability or social or economic situation?",
        "Point (b) turns on this.",
    ),
    "influence.materially_distorts_behaviour": (
        ["5.1.a", "5.1.b"],
        "Does it have the aim or effect of materially distorting people's behaviour?",
        "Both points require this element.",
    ),
    "influence.significant_harm_likely": (
        ["5.1.a", "5.1.b"],
        "Is that behaviour likely to cause significant harm?",
        "Both points require this element.",
    ),
}
SCOPE: dict[str, tuple[list[str], str, str]] = {
    "scope.human_assessment_on_verifiable_facts": (
        ["5.1.d"],
        "Does it only support a human assessment already based on objective, verifiable facts?",
        "Point (d) treats such systems separately.",
    ),
    "scope.untargeted_collection": (
        ["5.1.e"],
        "Are facial images collected without a target?",
        "Point (e) covers untargeted scraping.",
    ),
    "scope.builds_facial_recognition_database": (
        ["5.1.e"],
        "Does it create or expand a facial recognition database?",
        "Point (e) covers such databases.",
    ),
    "scope.emotions_of_workers_or_students": (
        ["5.1.f"],
        "Are the emotions those of workers or students?",
        "Point (f) covers the workplace and education.",
    ),
    "scope.medical_or_safety_reasons": (
        ["5.1.f"],
        "Is it put in place for medical or safety reasons?",
        "Point (f) has an exception for these reasons.",
    ),
    "scope.dataset_labelling_or_filtering_only": (
        ["5.1.g"],
        "Does it only label or filter lawfully acquired biometric datasets, or categorise "
        "in law enforcement?",
        "Point (g) treats these uses separately.",
    ),
    "scope.remote_identification": (
        ["5.1.h"],
        "Are people identified at a distance, without taking part?",
        "Point (h) covers remote identification.",
    ),
    "scope.law_enforcement_purpose": (
        ["5.1.h"],
        "Is it used for law enforcement?",
        "Point (h) covers law enforcement use.",
    ),
    "scope.article_5_1_h_objective": (
        ["5.1.h"],
        "Is each use strictly necessary for an objective in Article 5(1)(h)(i) to (iii)?",
        "Point (h) lists these objectives.",
    ),
}


def _unanswered(
    system: SystemDescription, table: dict[str, tuple[list[str], str, str]], *, blocking: bool
) -> list[OpenQuestion]:
    questions = []
    for field, (points, question, why) in table.items():
        block, name = field.split(".")
        if getattr(getattr(system, block), name) == UNANSWERED:
            questions.append(
                OpenQuestion(
                    field=field,
                    points=points,
                    question=question,
                    why_it_matters=why,
                    blocking=blocking,
                )
            )
    return questions


def points_with_blank_answers(system: SystemDescription) -> set[str]:
    """The points with an `influence` question that is not answered."""
    return {p for q in _unanswered(system, INFLUENCE, blocking=True) for p in q.points}


def _facts_by_block() -> dict[str, list[str]]:
    """Every block of facts, and the path of each fact in it, inner blocks included."""
    found: dict[str, list[str]] = {}

    def walk(path: str, model: type[BaseModel]) -> list[str]:
        facts: list[str] = []
        found[path] = facts
        for name, field in model.model_fields.items():
            inner = field.annotation
            if isinstance(inner, type) and issubclass(inner, BaseModel):
                facts += walk(f"{path}.{name}", inner)
            else:
                facts.append(f"{path}.{name}")
        return facts

    for name in FACT_BLOCKS:
        block = SystemDescription.model_fields[name].annotation
        assert isinstance(block, type)
        walk(name, block)
    return found


FACTS: dict[str, list[str]] = _facts_by_block()


def is_fact(field: str) -> bool:
    return any(field in facts for facts in FACTS.values())


def is_text_fact(field: str) -> bool:
    """The `other` fields hold text or null. Every other fact is true or false."""
    return is_fact(field) and field.endswith(".other")


def missing_facts(
    system: SystemDescription, points_by_field: Mapping[str, Collection[str]]
) -> list[OpenQuestion]:
    """One blocking question for each fact that is not in the declaration."""
    questions = []
    for field in facts_not_given(system):
        question = "Is this true or false for the system?"
        read_as = "false"
        if is_text_fact(field):
            question, read_as = "Is there anything else to declare here?", "empty"
        readers = points_by_field.get(field, ())
        questions.append(
            OpenQuestion(
                field=field,
                points=[point for point in ARTICLE_5_CATEGORIES if point in readers],
                question=question,
                why_it_matters=f"The file does not say. It was read as {read_as}.",
                blocking=True,
            )
        )
    return questions


def open_questions(
    system: SystemDescription,
    *,
    fired: Collection[str],
    points_by_field: Mapping[str, Collection[str]],
    not_screened: Sequence[str],
    preview: bool,
) -> list[OpenQuestion]:
    """Everything still open. A preview has no blocking question: it is never complete anyway.

    `points_by_field` has every field the ruleset reads and the points that read it.
    """
    blocking = not preview
    questions: list[OpenQuestion] = []
    if not preview:
        for field in fields_to_fill_in(system):
            question, why = _IDENTITY[field]
            questions.append(
                OpenQuestion(
                    field=field, points=[], question=question, why_it_matters=why, blocking=True
                )
            )
        questions += missing_facts(system, points_by_field)

    influence = _unanswered(system, INFLUENCE, blocking=blocking)
    noticed = [point for rule, point in NOTICE_RULES.items() if rule in fired]
    if noticed and not influence:
        # Only a custom rule that reuses a notice rule's id gets here.
        influence = [
            OpenQuestion(
                field="influence",
                points=noticed,
                question="Which of the influence questions does the ruleset still need?",
                why_it_matters="A rule in the ruleset says that they are not all answered.",
                blocking=blocking,
            )
        ]
    questions += influence

    questions += [
        OpenQuestion(
            field=RULESET_FIELD,
            points=[point],
            question="Which ruleset covers this point?",
            why_it_matters=(
                "The active ruleset has no rules for this point, so it was not screened."
            ),
            blocking=blocking,
        )
        for point in not_screened
    ]
    # A scope answer matters only when the ruleset reads it.
    scope = {field: row for field, row in SCOPE.items() if field in points_by_field}
    return questions + _unanswered(system, scope, blocking=False)


def screening_status(questions: Sequence[OpenQuestion], *, preview: bool) -> ScreeningStatus:
    if preview:
        return "preview"
    return "incomplete" if any(question.blocking for question in questions) else "complete"
