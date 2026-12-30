"""Which ruleset is in use, and loading it. Nothing else opens a ruleset file.

The order is an explicit path, then the selection saved by `litmus
use-ruleset`, then the bundled ruleset. A selection that cannot be used is an
error: screening with another ruleset than the user chose would go unnoticed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from litmusai import __version__
from litmusai.categories import DEFAULT_RULESET_PATH, RULESET_DIR
from litmusai.errors import InputError, RulesetError, validation_details
from litmusai.files import read_json, repository_path, write_text
from litmusai.models.report import RulesetSource
from litmusai.models.ruleset import Ruleset
from litmusai.wording import provenance_label

_RESET_FIX = "run litmus use-ruleset --reset to use the bundled ruleset."


def load_ruleset(path: Path) -> Ruleset:
    """Read and check a ruleset file. RulesetError on any failure."""
    try:
        data = read_json(path)
    except InputError as exc:
        raise RulesetError(exc.context, exc.problem, exc.fix) from exc
    try:
        return Ruleset.model_validate(data)
    except ValidationError as exc:
        raise RulesetError(
            f"in ruleset {path}",
            "the ruleset is not valid",
            "correct the problems listed below, then run litmus verify-ruleset.",
            validation_details(exc),
        ) from exc


@dataclass(frozen=True, slots=True)
class ResolvedRuleset:
    ruleset: Ruleset
    source: RulesetSource
    path: Path

    @property
    def bundled(self) -> bool:
        return self.source == "bundled" or is_bundled_content(self.ruleset)

    @property
    def label(self) -> str:
        signature = self.ruleset.signature
        return provenance_label(
            self.ruleset.ruleset_version,
            signature.signer_name if signature else None,
            signature.signed_date if signature else None,
            self.bundled,
        )

    @property
    def report_path(self) -> str | None:
        """The path a report carries. None for the bundled file: it only says where Python is."""
        return None if self.source == "bundled" else repository_path(self.path)

    def describe(self) -> str:
        """Where the ruleset came from, for people."""
        if self.source == "bundled":
            return f"bundled with litmus-screener {__version__}"
        origin = "--ruleset" if self.source == "explicit" else "saved selection"
        return f"{origin}, {self.path}"


def resolve_ruleset(explicit: Path | None = None) -> ResolvedRuleset:
    """The ruleset in use. RulesetError when it cannot be loaded; never falls back."""
    if explicit is not None:
        return ResolvedRuleset(load_ruleset(explicit), "explicit", explicit)
    saved = _saved_path()
    if saved is None:
        return ResolvedRuleset(load_ruleset(DEFAULT_RULESET_PATH), "bundled", DEFAULT_RULESET_PATH)
    try:
        return ResolvedRuleset(load_ruleset(saved), "saved", saved)
    except RulesetError as exc:
        raise RulesetError(
            f"in the saved ruleset selection, {saved}",
            exc.problem,
            f"restore or correct the file, or {_RESET_FIX}",
            exc.details,
        ) from exc


# ── The saved selection ──


def config_file() -> Path | None:
    """Where the selection is saved, or None when there is no home folder."""
    try:
        return Path.home() / ".config" / "litmusai" / "active-ruleset.json"
    except RuntimeError:
        return None


def _saved_path() -> Path | None:
    config = config_file()
    if config is None:
        return None
    try:
        # Not `exists()`: it answers False for a link whose target is gone.
        config.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise RulesetError(f"reading {config}", str(exc.strerror), _RESET_FIX) from exc
    try:
        target = read_json(config).get("path")
    except InputError as exc:
        raise RulesetError(exc.context, exc.problem, _RESET_FIX) from exc
    if not isinstance(target, str) or not target.strip():
        raise RulesetError(f"reading {config}", "it names no ruleset file", _RESET_FIX)
    return Path(target)


def selection_is_saved() -> bool:
    """True when a selection exists, usable or not. Never reads it and never fails."""
    config = config_file()
    try:
        return config is not None and bool(config.lstat())
    except OSError:
        return False


def save_selection(path: Path) -> Path:
    """Save the ruleset to use from now on. Returns the file the selection is saved in."""
    config = config_file()
    if config is None:
        raise InputError(
            "saving the ruleset selection",
            "no home folder was found",
            "pass --ruleset on each run instead.",
        )
    try:
        config.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise InputError(
            f"writing {config}",
            f"the folder cannot be created ({exc.strerror})",
            "check that you may write to your home folder.",
        ) from exc
    write_text(config, json.dumps({"path": str(path.resolve())}))
    return config


def reset_selection() -> bool:
    """Remove the saved selection without reading it. False when nothing was saved."""
    config = config_file()
    if config is None:
        return False
    try:
        config.unlink()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError as exc:
        raise InputError(f"removing {config}", str(exc.strerror), "delete it by hand.") from exc
    return True


def is_bundled_content(ruleset: Ruleset) -> bool:
    """True when the ruleset is one of the package's own, rule for rule.

    The version string alone proves nothing: anyone can write it in a file.
    """
    return any(
        load_ruleset(path) == ruleset
        for path in RULESET_DIR.glob("*.json")
        if path.stem == ruleset.ruleset_version
    )
