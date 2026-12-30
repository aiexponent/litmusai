"""The exit code of a screen that ran. Errors exit 2 before this is asked."""

from __future__ import annotations

from enum import StrEnum

from litmusai.errors import ExitCode
from litmusai.models.report import ScreeningStatus, Verdict


class FailOn(StrEnum):
    red = "red"
    amber = "amber"
    none = "none"


_MEETS: dict[FailOn, tuple[Verdict, ...]] = {
    FailOn.red: ("red",),
    FailOn.amber: ("red", "amber"),
    FailOn.none: (),
}


def gate(verdict: Verdict, status: ScreeningStatus | None, fail_on: FailOn) -> ExitCode:
    """A met threshold comes first, then an incomplete screen.

    The test is "not complete", so a status this version does not know, or no
    status at all, can never pass.
    """
    if verdict in _MEETS[fail_on]:
        return ExitCode.THRESHOLD_MET
    if fail_on is FailOn.none or status == "preview":
        return ExitCode.OK
    if status != "complete":
        return ExitCode.INCOMPLETE
    return ExitCode.OK
