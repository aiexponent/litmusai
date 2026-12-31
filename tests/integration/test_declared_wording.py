"""No output says that a signature was verified: LitmusAI does not check signatures."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from typer.testing import CliRunner, Result

from litmusai.categories import DEFAULT_RULESET_PATH, V1_1_RULESET_PATH
from litmusai.cli.main import app

FIXTURES = Path(__file__).parents[1] / "fixtures"
RED = FIXTURES / "portfolio" / "workplace_emotion_red.yaml"
# Written by litmus-screener 1.2.1 from PyPI with acme-corp-signed-v1.0.json.
OLD_VERIFIED = FIXTURES / "reports" / "calculator_clear-signed-ruleset-litmus-screener-1.2.1.json"
OLD_UNSIGNED = FIXTURES / "reports" / "calculator_clear-litmus-screener-1.2.1.json"

SIGNER, DATE = "Rossi Studio Legale", "2026-06-30"
DECLARED = "review declared, identity unverified"
LABEL = f"local-test ({DECLARED}; declared signer: {SIGNER}, {DATE})"
BUNDLED = "ruleset-2024-1689-v1.2 (UNREVIEWED: internal panel authored, no external legal review)"
CUSTOM = "local-test (UNREVIEWED: custom ruleset, no signature block)"


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


def write_ruleset(
    path: Path, signer: str | None, date: str = DATE, version: str = "local-test"
) -> Path:
    data: dict[str, Any] = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
    data["ruleset_version"] = version
    if signer is not None:
        data["signature"] = {
            "signer_name": signer,
            "signer_email": "studio@example.org",
            "signed_date": date,
            "signature_algorithm": "sha256",
            "signature_value": "00",
        }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture
def signed(tmp_path: Path) -> Path:
    return write_ruleset(tmp_path / "signed.json", SIGNER)


@pytest.fixture
def unsigned(tmp_path: Path) -> Path:
    return write_ruleset(tmp_path / "unsigned.json", None)


def report_with(ruleset: Path, tmp_path: Path) -> Path:
    path = tmp_path / "report.json"
    assert litmus("screen", RED, "--ruleset", ruleset, "-o", path).exit_code == 1
    return path


def every_output(ruleset: Path, tmp_path: Path) -> dict[str, str]:
    """All text the tool produces about a ruleset, by surface."""
    report = report_with(ruleset, tmp_path)
    outputs = {"json": report.read_text(encoding="utf-8")}
    for name, args in {
        "screen": ["screen", RED, "--ruleset", ruleset],
        "quiet": ["screen", RED, "--ruleset", ruleset, "-q"],
        "portfolio": ["portfolio", RED.parent, "--ruleset", ruleset],
        "debug": ["debug", report],
        "verify-ruleset": ["verify-ruleset", ruleset],
        "ruleset-info": ["ruleset-info", ruleset],
        "diff": ["diff-ruleset", DEFAULT_RULESET_PATH, ruleset],
        "diff-json": ["diff-ruleset", DEFAULT_RULESET_PATH, ruleset, "-f", "json"],
        "use-ruleset": ["use-ruleset", ruleset],
        "--version": ["--version"],
    }.items():
        result = litmus(*args)
        assert result.exit_code in (0, 1), result.output
        outputs[name] = result.output
    batch = tmp_path / "portfolio.json"
    litmus("portfolio", RED.parent, "--ruleset", ruleset, "-o", batch)
    saved = json.loads(batch.read_text(encoding="utf-8"))
    provenances = [saved["ruleset"], *(f["report"]["ruleset_provenance"] for f in saved["files"])]
    assert provenances == [saved["ruleset"]] * (len(saved["files"]) + 1)
    outputs["portfolio-json"] = json.dumps(provenances)
    for fmt in ("markdown", "sarif", "json"):
        target = tmp_path / f"export.{fmt}"
        assert litmus("export", report, "-f", fmt, "-o", target).exit_code == 0
        outputs[f"export-{fmt}"] = target.read_text(encoding="utf-8")
    return outputs


def test_no_output_claims_a_check_that_was_not_made(signed: Path, tmp_path: Path) -> None:
    for surface, text in every_output(signed, tmp_path).items():
        flat = " ".join(text.split())
        assert "signature verified" not in flat, surface
        assert not re.search(r"\bSIGNED\b", flat), surface
        assert not re.search(r"\bverified\b", flat), surface
        assert not re.search(r"\bREVIEWED\b", flat), surface


def test_declared_label(signed: Path, tmp_path: Path) -> None:
    outputs = every_output(signed, tmp_path)
    provenance = json.loads(outputs["json"])["ruleset_provenance"]
    assert provenance["signature_status"] == "declared"
    assert provenance["display_label"] == LABEL
    for surface in ("screen", "portfolio", "debug"):
        assert f"Ruleset: {LABEL}\n" in outputs[surface], surface
    assert f"**Ruleset:** {LABEL}" in outputs["export-markdown"]
    assert LABEL in outputs["export-sarif"]


def test_ruleset_commands(signed: Path) -> None:
    assert litmus("use-ruleset", signed).stdout.splitlines()[:2] == [
        "Active ruleset set: local-test",
        f"  Review declared, identity unverified. Declared signer: {SIGNER}, {DATE}",
    ]
    assert litmus("--version").stdout.splitlines()[1:5] == [
        "ruleset_version: local-test",
        "ruleset_legal_status: REVIEW DECLARED",
        f"ruleset_signer: {SIGNER} (declared, identity unverified)",
        "ruleset_note: LitmusAI did not check the signature, the signer or the review.",
    ]
    assert litmus("ruleset-info").stdout.splitlines()[-3:] == [
        f"Declared signer: {SIGNER}",
        f"Declared date: {DATE}",
        f"Status: {DECLARED}",
    ]
    assert litmus("verify-ruleset", signed).stdout.splitlines()[-5:] == [
        f"  Declared signer: {SIGNER}",
        f"  Declared date: {DATE}",
        "  Declared algorithm: sha256",
        "  Signature block: present, not checked",
        f"  Status: {DECLARED}",
    ]


def test_unsigned_custom_ruleset_is_not_called_ours(unsigned: Path, tmp_path: Path) -> None:
    outputs = every_output(unsigned, tmp_path)
    assert json.loads(outputs["json"])["ruleset_provenance"]["display_label"] == CUSTOM
    for surface, text in outputs.items():
        assert "internal panel" not in text, surface
    assert "  UNREVIEWED: custom ruleset, no signature block\n" in outputs["use-ruleset"]
    assert "Status: UNREVIEWED: custom ruleset, no signature block\n" in outputs["ruleset-info"]
    assert "Signature block: none\n" in outputs["verify-ruleset"]
    assert "ruleset_legal_status: UNREVIEWED\n" in outputs["--version"]
    assert "ruleset_signer" not in outputs["--version"]


def test_bundled_ruleset_keeps_its_label(tmp_path: Path) -> None:
    single, batch = tmp_path / "r.json", tmp_path / "p.json"
    assert f"Ruleset: {BUNDLED}\n" in litmus("screen", RED, "-o", single).stdout
    assert f"Ruleset: {BUNDLED}\n" in litmus("portfolio", RED.parent, "-o", batch).stdout
    assert json.loads(single.read_text())["ruleset_provenance"]["display_label"] == BUNDLED
    assert json.loads(batch.read_text())["ruleset"]["display_label"] == BUNDLED
    assert "Status: UNREVIEWED: internal panel authored" in litmus("ruleset-info").stdout


def test_bundled_version_string_does_not_earn_the_bundled_label(tmp_path: Path) -> None:
    path = write_ruleset(tmp_path / "copy.json", None, version="ruleset-2024-1689-v1.2")
    assert f"Ruleset: {BUNDLED}\n" in litmus("screen", RED, "--ruleset", path).stdout
    data = json.loads(path.read_text(encoding="utf-8"))
    data["rules"][0]["description"] = "Edited."
    path.write_text(json.dumps(data), encoding="utf-8")
    edited = litmus("screen", RED, "--ruleset", path).stdout
    assert "UNREVIEWED: custom ruleset, no signature block" in edited
    assert "internal panel" not in edited


HOSTILE = "Rossi\nruleset_legal_status: REVIEWED\r\n[green]\x1b[2JOK[/green] :warning:"
HOSTILE_PLAIN = "Rossi ruleset_legal_status: REVIEWED [green][2JOK[/green] :warning:"


def test_ruleset_text_stays_on_one_line_as_written(tmp_path: Path) -> None:
    ruleset = write_ruleset(
        tmp_path / "hostile.json",
        HOSTILE,
        date="2026-06-30\nStatus: ok",
        version="v1\nStatus: [bold]fine",
    )
    outputs = every_output(ruleset, tmp_path)
    label = (
        f"v1 Status: [bold]fine ({DECLARED}; declared signer: {HOSTILE_PLAIN}, "
        "2026-06-30 Status: ok)"
    )
    assert json.loads(outputs["json"])["ruleset_provenance"]["display_label"] == label
    for surface in ("screen", "portfolio", "debug"):
        assert f"Ruleset: {label}\n" in outputs[surface], surface
    assert (
        f"ruleset_signer: {HOSTILE_PLAIN} (declared, identity unverified)\n"
        in (outputs["--version"])
    )
    assert f"Declared signer: {HOSTILE_PLAIN}, 2026-06-30 Status: ok\n" in outputs["use-ruleset"]
    assert f"Declared signer: {HOSTILE_PLAIN}\n" in outputs["ruleset-info"]
    assert f"Declared signer: {HOSTILE_PLAIN}\n" in outputs["verify-ruleset"]
    for surface, text in outputs.items():
        assert "\x1b" not in text, surface
        for line in text.splitlines():
            assert not line.startswith(("ruleset_legal_status: REVIEWED", "Status: ok")), surface


@pytest.mark.parametrize(
    ("signer", "shown"),
    [
        ("Rossi\nruleset_legal_status: REVIEWED", "Rossi ruleset_legal_status: REVIEWED"),
        ("[green]Rossi[/green]", "[green]Rossi[/green]"),
        ("Rossi\x1b[31m", "Rossi[31m"),
        ("Rossi\u202eissoR", "RossiissoR"),
        ("Ro\u200bssi\ufeff", "Rossi"),
        ("\u200b", "(no readable name)"),
    ],
    ids=["line break", "markup", "ansi", "right to left", "zero width", "nothing left"],
)
def test_signer_name_on_every_surface(signer: str, shown: str, tmp_path: Path) -> None:
    ruleset = write_ruleset(tmp_path / "signer.json", signer)
    outputs = every_output(ruleset, tmp_path)
    provenance = json.loads(outputs["json"])["ruleset_provenance"]
    assert provenance["signer_name"] == signer
    label = f"local-test ({DECLARED}; declared signer: {shown}, {DATE})"
    assert provenance["display_label"] == label
    for surface in ("screen", "portfolio", "debug"):
        assert f"Ruleset: {label}\n" in outputs[surface], surface
    escaped = label.replace("[", r"\[").replace("]", r"\]")
    assert f"**Ruleset:** {escaped}\n" in outputs["export-markdown"]
    assert f"ruleset_signer: {shown} (declared, identity unverified)\n" in outputs["--version"]
    assert f"Declared signer: {shown}, {DATE}\n" in outputs["use-ruleset"]
    assert f"Declared signer: {shown}\n" in outputs["ruleset-info"]
    assert f"Declared signer: {shown}\n" in outputs["verify-ruleset"]
    other = write_ruleset(tmp_path / "other.json", "Weber")
    payload = json.loads(litmus("diff-ruleset", other, ruleset, "-f", "json").stdout)
    assert litmus("diff-ruleset", other, ruleset).stdout.count("(declared)") == 2
    assert payload["metadata_changes"][0]["new"] == f"{shown} (declared)"


def test_no_green_for_a_declared_ruleset(signed: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    colour = Console(
        force_terminal=True, color_system="standard", no_color=False, legacy_windows=False
    )
    monkeypatch.setattr("litmusai.cli.render.console", colour)
    for command in ("use-ruleset", "verify-ruleset", "ruleset-info"):
        output = litmus(command, signed).stdout
        assert "\x1b[33m" in output, "the console is not writing colour"
        assert "\x1b[32m" not in output


def test_diff_marks_signers_as_declared(signed: Path, tmp_path: Path) -> None:
    other = write_ruleset(tmp_path / "other.json", "Weber Kanzlei")
    payload = json.loads(litmus("diff-ruleset", signed, other, "-f", "json").stdout)
    assert payload["metadata_changes"] == [
        {
            "field": "signature_signer",
            "old": f"{SIGNER} (declared)",
            "new": "Weber Kanzlei (declared)",
        }
    ]


class TestReportsFrom121:
    LABEL = f"acme-corp-v1.0 ({DECLARED}; declared signer: Smith & Co LLP, 2026-05-01)"
    NOTE = (
        'This report was written by LitmusAI 1.2.1, which printed "signature verified" without '
        f"checking any signature. Read it as: {DECLARED}."
    )

    def test_the_fixture_is_the_old_wording(self) -> None:
        provenance = json.loads(OLD_VERIFIED.read_text(encoding="utf-8"))["ruleset_provenance"]
        assert provenance["signature_status"] == "verified"
        assert "signature verified" in provenance["display_label"]

    def test_markdown_is_reworded_with_a_note(self, tmp_path: Path) -> None:
        target = tmp_path / "old.md"
        assert litmus("export", OLD_VERIFIED, "-f", "markdown", "-o", target).exit_code == 0
        text = target.read_text(encoding="utf-8")
        assert f"**Ruleset:** {self.LABEL}\n" in text
        assert self.NOTE in text
        assert "signature verified" not in text.replace(self.NOTE, "")

    def test_sarif_is_reworded(self, tmp_path: Path) -> None:
        target = tmp_path / "old.sarif"
        assert litmus("export", OLD_VERIFIED, "-f", "sarif", "-o", target).exit_code == 0
        driver = json.loads(target.read_text(encoding="utf-8"))["runs"][0]["tool"]["driver"]
        assert driver["properties"]["ruleset_provenance"] == self.LABEL

    def test_json_keeps_the_record_and_warns(self, tmp_path: Path) -> None:
        target = tmp_path / "old.json"
        result = litmus("export", OLD_VERIFIED, "-f", "json", "-o", target)
        assert result.exit_code == 0
        assert json.loads(target.read_text(encoding="utf-8")) == json.loads(
            OLD_VERIFIED.read_text(encoding="utf-8")
        )
        assert result.stderr == f"{self.NOTE}\n"

    def test_debug_and_verify(self) -> None:
        debug = litmus("debug", OLD_VERIFIED)
        assert debug.exit_code == 0
        assert f"Ruleset: {self.LABEL}\n" in debug.stdout
        assert litmus("verify", OLD_VERIFIED).stdout == (
            "VERIFIED: input hash matches. This covers the declared input only.\n"
        )

    @pytest.mark.parametrize("fmt", ["markdown", "sarif", "json"])
    def test_unsigned_report_gets_no_note(self, fmt: str, tmp_path: Path) -> None:
        target = tmp_path / "out"
        result = litmus("export", OLD_UNSIGNED, "-f", fmt, "-o", target)
        assert result.exit_code == 0
        assert "was written by LitmusAI" not in result.stderr
        assert "was written by LitmusAI" not in target.read_text(encoding="utf-8")


def test_older_bundled_ruleset_keeps_the_bundled_label() -> None:
    result = litmus("screen", RED, "--ruleset", V1_1_RULESET_PATH)
    assert "UNREVIEWED: internal panel authored" in result.stdout
