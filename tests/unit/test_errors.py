"""LitmusError formatting, validation details and the plain-text filter."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError, model_validator

from litmusai.errors import ExitCode, InputError, LitmusError, validation_details
from litmusai.wording import plain, readable_name, visible


def test_exit_codes() -> None:
    assert {code.name: int(code) for code in ExitCode} == {
        "OK": 0,
        "THRESHOLD_MET": 1,
        "ERROR": 2,
        "HASH_MISMATCH": 3,
        "INCOMPLETE": 4,
    }


def test_first_line_states_the_problem_and_the_fix() -> None:
    error = InputError("reading a.yaml", "file not found", "check the path.")
    assert error.lines() == ["Error reading a.yaml: file not found. Fix: check the path."]
    assert error.exit_code == 2


def test_line_breaks_never_reach_the_output() -> None:
    error = LitmusError("reading a\nb", "one\r\ntwo\x1b[2J.", "x\ty", ["d\ne"])
    assert error.lines() == ["Error reading a b: one two[2J. Fix: x y", "  d e"]


def test_details_are_cut_after_ten() -> None:
    lines = LitmusError("in options", "p", "f", [f"d{i}" for i in range(13)]).lines()
    assert lines[1:11] == [f"  d{i}" for i in range(10)]
    assert lines[11:] == ["  and 3 more"]


class _Inner(BaseModel):
    size: int


class _Outer(BaseModel):
    inner: _Inner
    fail: bool = False

    @model_validator(mode="after")
    def _check(self) -> _Outer:
        if self.fail:
            raise ValueError("first\nsecond")
        return self


def test_validation_details_name_the_field() -> None:
    with pytest.raises(ValidationError) as caught:
        _Outer.model_validate({"inner": {"size": "x"}})
    (detail,) = validation_details(caught.value)
    assert detail.startswith("inner.size: ")
    assert "http" not in detail


def test_validation_details_give_one_line_per_message_line() -> None:
    with pytest.raises(ValidationError) as caught:
        _Outer.model_validate({"inner": {"size": 1}, "fail": True})
    assert validation_details(caught.value) == ["first", "second"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Smith & Co LLP", "Smith & Co LLP"),
        ("a\nb\r\nc\u2028d\x85e\tf  g", "a b c d e f g"),
        ("a\x00b\x1bc\x7fd", "abcd"),
        ("safe\u202etxt\u200b", "safetxt"),
        ("Müller 株式会社", "Müller 株式会社"),
        ("\ud800x", "x"),
    ],
)
def test_plain(raw: str, expected: str) -> None:
    assert plain(raw) == expected


@pytest.mark.parametrize(
    "code",
    [
        0x34F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180F, 0x200B, 0x2800, 0x3164,
        0xFE00, 0xFE0F, 0xFFA0, 0x13441, 0x13442, 0x1D159, 0xE0000, 0xE0100, 0xE0FFF,
    ],
    ids=hex,
)  # fmt: skip
def test_characters_that_show_nothing(code: int) -> None:
    assert visible(chr(code)) == ""
    assert visible(f"A{chr(code)}") == "A"
    assert readable_name(chr(code)) == "(no readable name)"


def test_a_readable_name_prints_as_written() -> None:
    assert readable_name("Rossi \u2705\ufe0f") == "Rossi \u2705\ufe0f"
