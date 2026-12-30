"""Wording shared by every output: one place per sentence, no imports from the package."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from typing import Any

# LitmusAI checks that a signature block is well formed and nothing else, so no
# text may say that a signature, a signer or a review was verified.
REVIEW_DECLARED = "review declared, identity unverified"
UNREVIEWED_BUNDLED = "UNREVIEWED: internal panel authored, no external legal review"
UNREVIEWED_CUSTOM = "UNREVIEWED: custom ruleset, no signature block"
SIGNATURE_NOT_CHECKED = "LitmusAI did not check the signature, the signer or the review."
SIGNATURE_STATUS_DESCRIPTION = (
    "unsigned: no signature block. declared: a signature block is present; LitmusAI did not "
    "check the signature, the signer or the review. verified: written by 1.0.0 to 1.2.1 for "
    "any signature block, without a check; read it as declared. invalid: reserved, never written."
)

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


def readable_name(name: str) -> str:
    """A signer name to print. A name of invisible characters would print as nothing."""
    return plain(name) or "(no readable name)"


def provenance_label(
    ruleset_version: str, signer_name: str | None, signed_date: str | None, bundled: bool
) -> str:
    """The one-line label a ruleset carries in every output."""
    if signer_name is not None:
        status = f"{REVIEW_DECLARED}; declared signer: {readable_name(signer_name)}, {signed_date}"
    else:
        status = UNREVIEWED_BUNDLED if bundled else UNREVIEWED_CUSTOM
    return plain(f"{ruleset_version} ({status})")


def ruleset_origin(source: str, path: object, version: str) -> str:
    """Where a ruleset came from, for people."""
    if source == "bundled":
        return f"bundled with litmus-screener {version}"
    return f"{'--ruleset' if source == 'explicit' else 'saved selection'}, {path}"


def _claims_a_checked_signature(report: Mapping[str, Any]) -> bool:
    return bool(report.get("ruleset_provenance", {}).get("signature_status") == "verified")


def stored_label(report: Mapping[str, Any]) -> str:
    """The ruleset label of a saved report, reworded when 1.0.0 to 1.2.1 wrote "verified"."""
    provenance = report.get("ruleset_provenance", {})
    if _claims_a_checked_signature(report):
        return provenance_label(
            str(provenance.get("ruleset_version")),
            str(provenance.get("signer_name")),
            str(provenance.get("signed_date")),
            bundled=False,
        )
    return plain(provenance.get("display_label", "unknown"))


def unchecked_signature_note(report: Mapping[str, Any]) -> str | None:
    """What to say next to a saved report whose stored text claims a verified signature."""
    if not _claims_a_checked_signature(report):
        return None
    version = plain(report.get("litmusai_version", "1.0.0 to 1.2.1"))
    return (
        f'This report was written by LitmusAI {version}, which printed "signature verified" '
        f"without checking any signature. Read it as: {REVIEW_DECLARED}."
    )
