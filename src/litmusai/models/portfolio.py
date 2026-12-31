"""Output model of `litmus portfolio`: one entry for every file in the folder."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from litmusai.models.report import RulesetProvenance, ScreeningReport


class FileError(BaseModel, extra="forbid"):
    message: str = Field(..., min_length=1)
    fix: str
    details: list[str] = Field(default_factory=list)


class ScreenedFile(BaseModel, extra="forbid"):
    path: str = Field(..., description="Relative to the folder, with forward slashes.")
    status: Literal["screened"] = "screened"
    report: ScreeningReport


class FailedFile(BaseModel, extra="forbid"):
    path: str = Field(..., description="Relative to the folder, with forward slashes.")
    status: Literal["error"] = "error"
    error: FileError


PortfolioFile = Annotated[ScreenedFile | FailedFile, Field(discriminator="status")]


class PortfolioCounts(BaseModel, extra="forbid"):
    total: int = Field(..., ge=0, description="screened plus errors.")
    screened: int = Field(..., ge=0, description="complete plus incomplete.")
    errors: int = Field(..., ge=0)
    red: int = Field(..., ge=0)
    amber: int = Field(..., ge=0)
    clear: int = Field(
        ..., ge=0, description="Overall verdict clear. Includes screens that are incomplete."
    )
    complete: int = Field(..., ge=0)
    incomplete: int = Field(..., ge=0)

    @classmethod
    def of(cls, files: Sequence[ScreenedFile | FailedFile]) -> PortfolioCounts:
        summaries = [file.report.summary for file in files if isinstance(file, ScreenedFile)]
        verdicts = [summary.overall_verdict for summary in summaries]
        complete = sum(summary.screening_status == "complete" for summary in summaries)
        return cls(
            total=len(files),
            screened=len(summaries),
            errors=len(files) - len(summaries),
            red=verdicts.count("red"),
            amber=verdicts.count("amber"),
            clear=verdicts.count("clear"),
            complete=complete,
            incomplete=len(summaries) - complete,
        )


class PortfolioReport(BaseModel, extra="forbid"):
    portfolio_version: Literal["1.0"] = "1.0"
    litmusai_version: str
    generated_at: datetime
    ruleset: RulesetProvenance
    counts: PortfolioCounts
    files: list[PortfolioFile]

    @model_validator(mode="after")
    def _validate_counts(self) -> PortfolioReport:
        if self.counts != PortfolioCounts.of(self.files):
            msg = "counts: they do not match the files"
            raise ValueError(msg)
        return self
