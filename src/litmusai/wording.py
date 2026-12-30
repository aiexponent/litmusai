"""Wording shared by every output: one place per sentence, no imports from the package."""

from __future__ import annotations

import unicodedata

_DROPPED = frozenset({"Cc", "Cf", "Cs"})  # control, invisible formatting, lone surrogates


def plain(text: object) -> str:
    """Text from a file, made safe to print on one line.

    Whitespace collapses to single spaces, and control and invisible formatting
    characters are removed, so a value cannot add a line or hide one.
    """
    kept = (
        " " if char.isspace() else char
        for char in str(text)
        if char.isspace() or unicodedata.category(char) not in _DROPPED
    )
    return " ".join("".join(kept).split())
