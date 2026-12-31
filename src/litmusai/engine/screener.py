"""Core Article 5 screening engine (PRD section 8.3)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal

from litmusai import __version__
from litmusai.categories import ARTICLE_5_CATEGORIES, CATEGORY_LABELS
from litmusai.engine.completeness import (
    RULESET_FIELD,
    UNANSWERED,
    missing_facts,
    open_questions,
    points_with_blank_answers,
    screening_status,
)
from litmusai.engine.expression import ExpressionError, evaluate, field_paths
from litmusai.engine.hashing import sha256_hash
from litmusai.errors import RuleEvaluationError
from litmusai.models.report import (
    CategoryResult,
    Citation,
    DeclaredFact,
    ReportSummary,
    ReportVersion,
    RulesetProvenance,
    RulesetSource,
    ScreeningReport,
)
from litmusai.models.ruleset import Rule, Ruleset
from litmusai.models.system import SystemDescription, is_given
from litmusai.wording import provenance_label

REPORT_VERSION: ReportVersion = "1.3"

_PENALTY = (
    "up to EUR 35M or 7% of worldwide annual turnover, whichever is higher; "
    "lower for SMEs (Art. 99(3), 99(6))"
)

_DISCLAIMERS = [
    "This is a screening tool, not legal advice.",
    "LitmusAI is not a notified body.",
    "Article 5 screening must be reviewed by qualified legal counsel.",
    "Screening does not confirm compliance with any other article of the EU AI Act.",
    (
        "The ruleset is a good-faith interpretation of Regulation (EU) 2024/1689, "
        "as amended by Regulation (EU) 2026/1744, and may not reflect the views of "
        "the European AI Office or national competent authorities."
    ),
]


def _build_ctx(system: SystemDescription) -> dict[str, Any]:
    return {"system": system.model_dump()}


Verdict = Literal["clear", "amber", "red"]
Confidence = Literal["high", "medium", "low"]


def _aggregate_verdict(verdicts: Sequence[str]) -> Verdict:
    if "red" in verdicts:
        return "red"
    if "amber" in verdicts:
        return "amber"
    return "clear"


def _aggregate_confidence(confidences: Sequence[str]) -> Confidence:
    order = {"low": 0, "medium": 1, "high": 2}
    if not confidences:
        return "high"
    result: str = min(confidences, key=lambda c: order.get(c, 0))
    return result  # type: ignore[return-value]


def format_applies_from(iso_date: str) -> str:
    """``2026-12-02`` to ``2 December 2026``; an unparsable value is returned as is."""
    try:
        d = date.fromisoformat(iso_date)
    except ValueError:
        return iso_date
    return f"{d.day} {d.strftime('%B %Y')}"


def _value(ctx: dict[str, Any], field: str) -> Any:
    value: Any = ctx["system"]
    for name in field.split("."):
        value = value[name]
    return value


def _declared_facts(
    rules: Sequence[Rule], ctx: dict[str, Any], system: SystemDescription
) -> list[DeclaredFact]:
    """The fields the rules read and the declaration sets, in the order the rules read them."""
    facts = []
    for field in dict.fromkeys(f for rule in rules for f in field_paths(rule.expression)):
        value = _value(ctx, field)
        if value is None or value == UNANSWERED or not is_given(system, field):
            continue
        facts.append(
            DeclaredFact(field=field, value=value.isoformat() if isinstance(value, date) else value)
        )
    return facts


def _main_field(rule: Rule, ctx: dict[str, Any]) -> str | None:
    """The field to point at: the first one that says something is there."""
    fields = field_paths(rule.expression)
    said = (f for f in fields if _value(ctx, f) not in (False, "no", None, "", [], UNANSWERED))
    return next(said, fields[0] if fields else None)


@dataclass(frozen=True, slots=True)
class Provenance:
    """What the caller knows about where the ruleset came from."""

    source: RulesetSource | None = None
    path: str | None = None
    bundled: bool = False


_UNKNOWN = Provenance()


class Screener:
    """Evaluates a SystemDescription against a Ruleset."""

    def __init__(self, ruleset: Ruleset, provenance: Provenance = _UNKNOWN) -> None:
        self._ruleset = ruleset
        self._provenance = provenance

    def provenance(self) -> RulesetProvenance:
        """What every report says about the ruleset."""
        ruleset, signature = self._ruleset, self._ruleset.signature
        signer_name = signature.signer_name if signature else None
        signed_date = signature.signed_date if signature else None
        return RulesetProvenance(
            ruleset_version=ruleset.ruleset_version,
            regulation=ruleset.regulation,
            effective_date=ruleset.effective_date,
            signer_name=signer_name,
            signed_date=signed_date,
            signature_status="declared" if signature else "unsigned",
            display_label=provenance_label(
                ruleset.ruleset_version, signer_name, signed_date, self._provenance.bundled
            ),
            source=self._provenance.source,
            path=self._provenance.path,
        )

    def screen(
        self,
        system: SystemDescription,
        *,
        timestamp: datetime | None = None,
        declaration_path: str | None = None,
        line_of: Callable[[str], int] | None = None,
        inferred_facts: Sequence[DeclaredFact] | None = None,
    ) -> ScreeningReport:
        """Screen one system.

        `line_of` gives the line of a field in the declaration file. Passing
        `inferred_facts`, even an empty list, says that the system was inferred
        from free text: the report is then a preview.
        """
        ctx = _build_ctx(system)
        input_hash = sha256_hash(system.model_dump())
        ts = timestamp or datetime.now(tz=UTC)

        category_results: dict[str, CategoryResult] = {}
        blank = points_with_blank_answers(system)
        preview = inferred_facts is not None
        points_by_field: dict[str, set[str]] = {}
        for rule in self._ruleset.rules:
            for field in field_paths(rule.expression):
                points_by_field.setdefault(field, set()).add(rule.category)
        # Nobody declared the facts of a preview, so none can be missing.
        facts_open = [] if preview else missing_facts(system, points_by_field)
        without_facts = {point for question in facts_open for point in question.points}

        for cat_id in ARTICLE_5_CATEGORIES:
            cat_rules = [r for r in self._ruleset.rules if r.category == cat_id]
            triggered: list[str] = []
            fired_rules: list[Rule] = []
            verdicts: list[str] = []
            confidences: list[str] = []
            citations: list[Citation] = []
            remediations: list[str] = []
            applies_from: set[str] = set()

            for rule in cat_rules:
                try:
                    fired = evaluate(rule.expression, ctx)
                except ExpressionError as exc:
                    raise RuleEvaluationError(rule.id, str(exc)) from exc

                if fired:
                    triggered.append(rule.id)
                    fired_rules.append(rule)
                    verdicts.append(rule.verdict_if_triggered)
                    for cit_str in rule.citations:
                        citations.append(Citation(article=cit_str))
                    if rule.confidence_delta is not None:
                        confidences.append("low")
                    else:
                        confidences.append("high")
                    if rule.applies_from:
                        applies_from.add(rule.applies_from)

            verdict = _aggregate_verdict(verdicts)
            not_screened = not cat_rules
            if not_screened:
                confidence: Confidence = "low"
            else:
                confidence = _aggregate_confidence(confidences) if confidences else "high"

            if verdict == "clear" and cat_id in without_facts:
                confidence = "low"

            if verdict in ("red", "amber"):
                remediations.append("Seek qualified EU AI Act counsel before deployment.")

            facts: list[DeclaredFact] = []
            line: int | None = None
            if verdict != "clear":
                facts = _declared_facts(
                    [r for r in fired_rules if r.verdict_if_triggered != "clear"], ctx, system
                )
                if inferred_facts is not None:
                    # Every other value of a preview only means that no keyword matched.
                    facts = [fact for fact in facts if fact in inferred_facts]
                if line_of is not None:
                    main = next(r for r in fired_rules if r.verdict_if_triggered == verdict)
                    main_field = _main_field(main, ctx)
                    line = line_of(main_field) if main_field else 1

            category_results[cat_id] = CategoryResult(
                label=CATEGORY_LABELS.get(cat_id, cat_id),
                verdict=verdict,
                confidence=confidence,
                rationale=self._build_rationale(
                    cat_id,
                    verdict,
                    triggered,
                    not_screened,
                    sorted(applies_from),
                    confidence,
                    has_blank_answers=cat_id in blank,
                    has_missing_facts=cat_id in without_facts,
                ),
                triggered_rules=triggered,
                regulation_citations=citations,
                remediation=remediations,
                declared_facts=facts,
                declaration_line=line,
            )

        all_verdicts = [cr.verdict for cr in category_results.values()]
        overall = _aggregate_verdict(all_verdicts)
        red_count = all_verdicts.count("red")
        amber_count = all_verdicts.count("amber")
        clear_count = all_verdicts.count("clear")

        covered = {rule.category for rule in self._ruleset.rules}
        unscreened = [point for point in ARTICLE_5_CATEGORIES if point not in covered]
        questions = open_questions(
            system,
            fired={rule for result in category_results.values() for rule in result.triggered_rules},
            points_by_field=points_by_field,
            not_screened=unscreened,
            preview=preview,
        )
        if line_of is not None:
            for question in questions:
                if question.field != RULESET_FIELD:
                    question.declaration_line = line_of(question.field)

        return ScreeningReport(
            report_version=REPORT_VERSION,
            ruleset_version=self._ruleset.ruleset_version,
            litmusai_version=__version__,
            generated_at=ts,
            input_hash_sha256=input_hash,
            system=system,
            categories=category_results,
            summary=ReportSummary(
                overall_verdict=overall,
                red_count=red_count,
                amber_count=amber_count,
                clear_count=clear_count,
                requires_legal_review=overall in ("red", "amber"),
                highest_penalty_exposure=_PENALTY,
                screening_status=screening_status(questions, preview=preview),
                not_screened=unscreened,
            ),
            ruleset_provenance=self.provenance(),
            disclaimers=_DISCLAIMERS,
            overrides_applied=[],
            declaration_path=declaration_path,
            open_questions=questions,
            inferred_facts=list(inferred_facts or ()),
        )

    def _build_rationale(
        self,
        cat_id: str,
        verdict: str,
        triggered: list[str],
        not_screened: bool,
        applies_from: list[str],
        confidence: str,
        *,
        has_blank_answers: bool,
        has_missing_facts: bool,
    ) -> str:
        label = CATEGORY_LABELS.get(cat_id, cat_id)
        if not_screened:
            return (
                f"The active ruleset has no rules for {label}; Article {cat_id} was not screened."
            )
        rules_str = ", ".join(triggered)
        if verdict == "clear":
            if has_missing_facts:
                text = (
                    f"No rule gave red or amber for {label}, but the file does not state every "
                    f"fact for Article {cat_id}. This is not a pass. State them in system.yaml, "
                    "then screen again."
                )
            elif has_blank_answers:
                text = (
                    f"No rule gave red or amber for {label}, but not all questions for Article "
                    f"{cat_id} are answered. This is not a pass. Answer them in system.yaml, "
                    "then screen again."
                )
            else:
                nothing = "No rule gave red or amber" if triggered else "No rules triggered"
                text = (
                    f"{nothing} for {label} on the declared facts. "
                    f"This does not confirm that Article {cat_id} does not apply."
                )
            if triggered:
                text += f" Rules triggered: {rules_str}. Confidence: {confidence}."
            return text
        if verdict == "amber":
            text = (
                f"Amber for {label}. Rules triggered: {rules_str}. "
                f"Requires legal review before deployment."
            )
        else:
            text = (
                f"RED for {label}. Rules triggered: {rules_str}. "
                f"System likely falls within Article {cat_id} prohibition."
            )
        if applies_from:
            dates = " and ".join(format_applies_from(d) for d in applies_from)
            text += f" The prohibition applies from {dates}."
        return text
