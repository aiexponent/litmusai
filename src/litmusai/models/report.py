"""Output models for LitmusAI screening reports: PRD §7.2, FR-36."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from litmusai.categories import ARTICLE_5_CATEGORIES, OMNIBUS_CATEGORIES
from litmusai.models.system import SystemDescription, facts_not_given, fields_to_fill_in
from litmusai.wording import SIGNATURE_STATUS_DESCRIPTION

Verdict = Literal["clear", "amber", "red"]
Confidence = Literal["high", "medium", "low"]
ReportVersion = Literal["1.0", "1.1", "1.2", "1.3"]
ScreeningStatus = Literal["complete", "incomplete", "preview"]
RulesetSource = Literal["explicit", "saved", "bundled"]
SignatureStatus = Literal["unsigned", "declared", "verified", "invalid"]

# Rules that fire, with a clear verdict, when a point's questions are unanswered.
NOTICE_RULES: dict[str, str] = {
    "rule_a_questions_not_answered": "5.1.a",
    "rule_b_questions_not_answered": "5.1.b",
}

# No report may name a folder of the machine it was written on.
_NOT_RELATIVE = re.compile(r"$|/|\\\\|[A-Za-z]:[\\/]|(.*/)?\.\.(/|$)", re.DOTALL)

# JSON Schema for what the model checks below require of a 1.3 report.
_STATUS_REQUIRED_FROM_1_3: dict[str, Any] = {
    "if": {"properties": {"report_version": {"const": "1.3"}}},
    "then": {
        "properties": {
            "summary": {
                "properties": {"screening_status": {"enum": ["complete", "incomplete", "preview"]}},
                "required": ["screening_status"],
            }
        }
    },
}


class Citation(BaseModel, extra="forbid"):
    article: str = Field(..., min_length=1)
    recital: str | None = None


class DeclaredFact(BaseModel, extra="forbid"):
    """One field of the declaration and its value. A date is its ISO text."""

    field: str
    value: bool | str | list[str]


class OpenQuestion(BaseModel, extra="forbid"):
    """Something the declaration or the ruleset leaves open."""

    field: str
    points: list[str]
    question: str
    why_it_matters: str
    blocking: bool = Field(..., description="true when it is a reason the screen is incomplete.")
    declaration_line: int | None = Field(
        default=None, ge=1, description="The line of the field, or of the block it belongs in."
    )


class CategoryResult(BaseModel, extra="forbid"):
    label: str
    verdict: Verdict
    confidence: Confidence
    rationale: str = Field(..., min_length=1)
    triggered_rules: list[str] = Field(default_factory=list)
    regulation_citations: list[Citation] = Field(default_factory=list)
    remediation: list[str] = Field(default_factory=list)
    declared_facts: list[DeclaredFact] = Field(
        default_factory=list,
        description=(
            "For amber and red: the fields that the triggered rules read and the declaration "
            "sets. Never a default."
        ),
    )
    declaration_line: int | None = Field(
        default=None, ge=1, description="For amber and red: the line of the main fact, from 1."
    )

    @property
    def has_no_rules(self) -> bool:
        """The ruleset had no rules for this point. Every version says so in the rationale."""
        return self.rationale.rstrip().endswith("was not screened.")


class ReportSummary(BaseModel, extra="forbid"):
    overall_verdict: Verdict
    red_count: int = Field(..., ge=0)
    amber_count: int = Field(..., ge=0)
    clear_count: int = Field(
        ...,
        ge=0,
        description=(
            "Points with verdict clear. Includes the points in not_screened, "
            "which were not checked."
        ),
    )
    requires_legal_review: bool = Field(
        ...,
        description=(
            "true when the overall verdict is red or amber. false does not mean that legal "
            "review is unnecessary."
        ),
    )
    highest_penalty_exposure: str
    screening_status: ScreeningStatus | None = Field(
        default=None, description="Required from report version 1.3. Earlier versions have none."
    )
    not_screened: list[str] = Field(
        default_factory=list, description="Points the ruleset has no rules for."
    )


class RulesetProvenance(BaseModel, extra="forbid"):
    ruleset_version: str
    regulation: str
    effective_date: str
    signer_name: str | None = None
    signed_date: str | None = None
    signature_status: SignatureStatus = Field(..., description=SIGNATURE_STATUS_DESCRIPTION)
    display_label: str
    source: RulesetSource | None = None
    path: str | None = Field(
        default=None, description="Relative path or file name. null for the bundled ruleset."
    )


class OverrideEntry(BaseModel, extra="forbid"):
    category: str
    verdict_before: Verdict
    verdict_after: Verdict
    rationale: str
    approver: str
    approver_email: EmailStr
    approved_at: datetime


class ScreeningReport(BaseModel, extra="forbid", json_schema_extra=_STATUS_REQUIRED_FROM_1_3):
    # "1.0": eight categories, litmus-screener 1.0.x. "1.1": ten categories
    # and the generative_media block. "1.2": the influence and scope blocks.
    # "1.3": screening status, open questions, declared facts and sources.
    report_version: ReportVersion = "1.3"
    ruleset_version: str
    litmusai_version: str
    generated_at: datetime
    input_hash_sha256: str = Field(..., min_length=64, max_length=64)
    system: SystemDescription = Field(
        ...,
        description=(
            "The declaration as it was read. A fact that open_questions lists as missing has "
            "its default here. Nobody declared it."
        ),
    )
    categories: dict[str, CategoryResult]
    summary: ReportSummary
    ruleset_provenance: RulesetProvenance
    disclaimers: list[str] = Field(default_factory=list)
    overrides_applied: list[OverrideEntry] = Field(default_factory=list)
    declaration_path: str | None = Field(
        default=None,
        description="Relative to the repository or the current folder, with forward slashes.",
    )
    open_questions: list[OpenQuestion] = Field(default_factory=list)
    inferred_facts: list[DeclaredFact] = Field(
        default_factory=list, description="Preview only: what was inferred from the free text."
    )

    @field_validator("input_hash_sha256")
    @classmethod
    def _validate_sha256(cls, v: str) -> str:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", v):
            msg = "input_hash_sha256 must be exactly 64 hex characters."
            raise ValueError(msg)
        return v

    @field_validator("declaration_path")
    @classmethod
    def _validate_relative(cls, v: str | None) -> str | None:
        if v is not None and _NOT_RELATIVE.match(v):
            msg = "declaration_path must be a relative path with forward slashes."
            raise ValueError(msg)
        return v

    @model_validator(mode="after")
    def _validate_consistency(self) -> ScreeningReport:
        """An edited report must not say more than its own parts do."""
        problems = [*self._category_problems(), *self._status_problems()]
        if problems:
            raise ValueError("\n".join(problems))
        return self

    def _category_problems(self) -> list[str]:
        problems = []
        expected = set(ARTICLE_5_CATEGORIES)
        if self.report_version == "1.0":
            expected -= OMNIBUS_CATEGORIES
        if set(self.categories) != expected:
            problems.append(
                f"categories: a {self.report_version} report has {len(expected)} points, "
                f"{', '.join(p for p in ARTICLE_5_CATEGORIES if p in expected)}"
            )
        verdicts = [category.verdict for category in self.categories.values()]
        worst = next((v for v in ("red", "amber") if v in verdicts), "clear")
        if self.summary.overall_verdict != worst:
            problems.append(f"summary.overall_verdict: the categories give {worst}")
        if self.summary.requires_legal_review != (worst != "clear"):
            problems.append(f"summary.requires_legal_review: the categories give {worst}")
        for verdict in ("red", "amber", "clear"):
            if getattr(self.summary, f"{verdict}_count") != verdicts.count(verdict):
                problems.append(
                    f"summary.{verdict}_count: the categories give {verdicts.count(verdict)}"
                )
        return problems

    def _status_problems(self) -> list[str]:
        status = self.summary.screening_status
        if self.report_version != "1.3":
            if status is not None:
                return [f"summary.screening_status: a {self.report_version} report has none"]
            return []
        if status is None:
            return ["summary.screening_status: a 1.3 report must have one"]

        problems = []
        if self.ruleset_provenance.signature_status not in ("unsigned", "declared"):
            problems.append(
                "ruleset_provenance.signature_status: a 1.3 report has unsigned or declared"
            )
        without_rules = [point for point, c in self.categories.items() if c.has_no_rules]
        if sorted(self.summary.not_screened) != sorted(without_rules):
            problems.append("summary.not_screened: it does not match the rationales")
        if self.inferred_facts and status != "preview":
            problems.append(f"inferred_facts: a {status} report has none")
        blocking = any(question.blocking for question in self.open_questions)
        if status == "incomplete" and not blocking:
            problems.append("open_questions: an incomplete report has a blocking question")
        if status != "incomplete" and blocking:
            problems.append(f"open_questions: a {status} report has no blocking question")
        if status == "complete" and self._has_gap():
            problems.append(
                "summary.screening_status: complete, but an answer is missing or a point was "
                "not screened"
            )
        return problems

    def _has_gap(self) -> bool:
        fired = {rule for category in self.categories.values() for rule in category.triggered_rules}
        return bool(
            self.summary.not_screened
            or fields_to_fill_in(self.system)
            or facts_not_given(self.system)
            or "not_answered" in self.system.influence.model_dump().values()
            or fired & NOTICE_RULES.keys()
        )
