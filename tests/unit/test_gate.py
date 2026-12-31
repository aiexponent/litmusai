"""The exit code of a screen that ran."""

from __future__ import annotations

import typing
from itertools import product
from typing import Any

import pytest

from litmusai.cli.gate import FailOn, gate
from litmusai.models.report import ScreeningStatus

MATRIX = {
    # (status, verdict): exit code under red, amber, none
    ("complete", "red"): (1, 1, 0),
    ("complete", "amber"): (0, 1, 0),
    ("complete", "clear"): (0, 0, 0),
    ("incomplete", "red"): (1, 1, 0),
    ("incomplete", "amber"): (4, 1, 0),
    ("incomplete", "clear"): (4, 4, 0),
    ("preview", "red"): (1, 1, 0),
    ("preview", "amber"): (0, 1, 0),
    ("preview", "clear"): (0, 0, 0),
}


@pytest.mark.parametrize(("case", "codes"), MATRIX.items())
def test_matrix(case: tuple[Any, Any], codes: tuple[int, int, int]) -> None:
    status, verdict = case
    assert tuple(gate(verdict, status, fail_on) for fail_on in FailOn) == codes


def test_the_matrix_is_whole() -> None:
    assert set(MATRIX) == set(product(typing.get_args(ScreeningStatus), ("red", "amber", "clear")))
    assert list(FailOn) == ["red", "amber", "none"]


@pytest.mark.parametrize("status", [None, "", "not_recorded", "Complete", "complete "])
def test_a_status_that_is_not_complete_never_passes(status: Any) -> None:
    assert gate("clear", status, FailOn.red) == 4
    assert gate("clear", status, FailOn.amber) == 4
    assert gate("clear", status, FailOn.none) == 0
