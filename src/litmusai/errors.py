"""Exit codes, and the errors the CLI reports in one line."""

from __future__ import annotations

from collections.abc import Sequence
from enum import IntEnum
from typing import TYPE_CHECKING, ClassVar, Final

from litmusai.wording import plain

if TYPE_CHECKING:
    from pydantic import ValidationError

_MAX_DETAILS = 10


class ExitCode(IntEnum):
    OK = 0
    THRESHOLD_MET = 1
    ERROR = 2
    HASH_MISMATCH = 3
    INCOMPLETE = 4


# `litmus diff-ruleset` only: the two files differ.
RULESETS_DIFFER: Final = 1


def notes(exc: BaseException) -> list[str]:
    """What the command added with `add_note`, one line each."""
    return [plain(note) for note in getattr(exc, "__notes__", ())]


class LitmusError(Exception):
    """A problem the user can fix. The CLI prints `lines()` and exits with `exit_code`.

    `context` starts in lower case and reads on from the word "Error":
    "reading system.yaml", "in options", "in ruleset acme.json".
    """

    exit_code: ClassVar[ExitCode] = ExitCode.ERROR

    def __init__(self, context: str, problem: str, fix: str, details: Sequence[str] = ()) -> None:
        super().__init__(context, problem, fix)
        self.context = context
        self.problem = problem
        self.fix = fix
        self.details = tuple(details)

    def lines(self) -> list[str]:
        problem = plain(self.problem).rstrip(" .:")
        lines = [f"Error {plain(self.context)}: {problem}. Fix: {plain(self.fix)}"]
        lines += [f"  {plain(detail)}" for detail in self.details[:_MAX_DETAILS]]
        hidden = len(self.details) - _MAX_DETAILS
        if hidden > 0:
            lines.append(f"  and {hidden} more")
        return lines + notes(self)

    def __str__(self) -> str:
        return "\n".join(self.lines())


class InputError(LitmusError):
    """Options, declaration files and output paths."""


class RulesetError(LitmusError):
    """A ruleset that cannot be read or used."""


class RuleEvaluationError(RulesetError):
    """A rule failed on a declaration, so its point was not screened."""

    def __init__(self, rule_id: str, problem: str) -> None:
        super().__init__(
            f"in rule {rule_id}",
            f"the expression cannot be evaluated: {problem}",
            "correct the rule, then run litmus verify-ruleset on the ruleset file.",
        )


class ReportError(LitmusError):
    """A file that is not a usable LitmusAI report."""


def validation_details(exc: ValidationError) -> list[str]:
    """One "dotted.path: message" per problem; a message with line breaks gives one per line."""
    details: list[str] = []
    for error in exc.errors(include_url=False, include_context=False, include_input=False):
        location = ".".join(str(part) for part in error["loc"])
        prefix = f"{location}: " if location else ""
        message = error["msg"].removeprefix("Value error, ")
        details += [f"{prefix}{line}" for line in message.splitlines()]
    return details
