"""Global pytest fixtures + network isolation enforcement.

We import pytest_socket here and leave its enablement to the CLI flag
`--disable-socket` in CI so local devs can still pull dependencies.
The full suite in CI always runs with sockets disabled: this is the
NFR-8 gate.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

# On GitHub Actions these make Typer print help in colour. It reads them once, on import.
for _variable in ("GITHUB_ACTIONS", "FORCE_COLOR", "PY_COLORS"):
    os.environ.pop(_variable, None)


@pytest.fixture(autouse=True)
def isolated_home(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Point the home folder at an empty one, for this process and for subprocesses.

    `litmus use-ruleset` saves a selection under the home folder. Without this,
    a selection saved by the developer would change test results.
    """
    home = tmp_path_factory.mktemp("home")
    for variable in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "APPDATA"):
        monkeypatch.setenv(variable, str(home))
    return home


@pytest.fixture
def minimal_system_dict() -> dict[str, Any]:
    """A well-formed SystemDescription payload with every field at its safest default.

    This is the 'clear' baseline: a calculator app for adults: used by
    AC-2 and as a starting point for most category-specific tests.
    """
    return {
        "name": "Adult Calculator",
        "version": "1.0.0",
        "provider": "AI Exponent LLC",
        "deployer": "AI Exponent LLC",
        "purpose": "Basic arithmetic for adult users.",
        "system_description": (
            "A stateless pocket calculator. No personal data processed, no "
            "behaviour influence, no ML model."
        ),
        "deployment_jurisdictions": ["EU"],
        "output_consumed_in_eu": True,
        "subject_population": {
            "categories": ["general_public"],
            "notes": None,
        },
        "inputs": {
            "biometric": False,
            "facial_images": False,
            "emotional_state_inference": False,
            "behaviour_history": False,
            "social_behaviour_data": False,
            "scraped_internet_data": False,
            "freetext_prompts": False,
            "other": None,
        },
        "outputs": {
            "individual_scores": False,
            "behaviour_predictions": False,
            "criminal_risk_predictions": False,
            "emotion_inferences": False,
            "sensitive_attribute_classifications": False,
            "freetext_generations": False,
            "detrimental_treatment_unrelated_context": False,
            "other": None,
        },
        "deployment_context": {
            "workplace": False,
            "education": False,
            "public_space": False,
            "real_time_operation": False,
            "law_enforcement_use": False,
            "healthcare": False,
            "financial_services": False,
            "other": None,
        },
        "generative_media": {
            "realistic_media_generation": False,
            "identifiable_persons": False,
            "intimate_depictions_possible": False,
            "intimate_depictions_intended": False,
            "minors_depictions_possible": False,
            "manipulation_within_1b_only": False,
            "safeguards": {
                "consent_demonstrable": False,
                "intimate_output_prevention": False,
                "csam_prevention": False,
                "misuse_correction": False,
                "documented": False,
            },
        },
        "mitigations": [],
        "metadata": {
            "last_reviewed": None,
            "owner": None,
            "reviewed_by": None,
        },
    }


@pytest.fixture
def fixed_timestamp() -> datetime:
    """A deterministic timestamp for byte-identical report comparisons."""
    return datetime(2026, 4, 15, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def declare(minimal_system_dict: dict[str, Any], tmp_path: Path) -> Callable[..., Path]:
    """Write a declaration that answers every influence question and is clear.

    Keyword-style changes go in a dict of dotted fields; None removes the field:
    declare("red.yaml", {"outputs.emotion_inferences": True, "influence": None}).
    """

    def write(name: str = "system.yaml", changes: dict[str, Any] | None = None) -> Path:
        data = deepcopy(minimal_system_dict)
        data["influence"] = {
            "subliminal_techniques": "no",
            "manipulative_or_deceptive_techniques": "no",
            "exploits_vulnerability": "no",
            "materially_distorts_behaviour": "no",
            "significant_harm_likely": "no",
        }
        for field, value in (changes or {}).items():
            *blocks, last = field.split(".")
            target = data
            for block in blocks:
                target = target.setdefault(block, {})
            if value is None:
                del target[last]
            else:
                target[last] = value
        path = tmp_path / name
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return path

    return write
