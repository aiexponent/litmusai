"""litmus screen: run Article 5 screening (FR-1 to FR-19, US-01, US-20)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from pydantic import ValidationError

from litmusai.cli.main import app
from litmusai.cli.render import print_ruleset_quiet, print_screening
from litmusai.declarations import load_declaration
from litmusai.engine.quickscreen import inferred_facts, quickscreen_to_system
from litmusai.engine.screener import Provenance, Screener
from litmusai.errors import ExitCode, InputError
from litmusai.files import write_text
from litmusai.models.report import ScreeningReport
from litmusai.models.system import SystemDescription
from litmusai.rulesets import ResolvedRuleset, resolve_ruleset
from litmusai.wording import plain


def _system_from_text(describe: str) -> SystemDescription:
    try:
        return quickscreen_to_system(describe)
    except ValidationError as exc:
        raise InputError(
            "in options", "the --describe text is not valid UTF-8", "correct the text."
        ) from exc


def _screen(
    path: Path | None, describe: str | None, ruleset_path: Path | None
) -> tuple[ScreeningReport, ResolvedRuleset]:
    resolved = resolve_ruleset(ruleset_path)
    screener = Screener(
        resolved.ruleset, Provenance(resolved.source, resolved.report_path, resolved.bundled)
    )
    if describe:
        system = _system_from_text(describe)
        report = screener.screen(system, inferred_facts=inferred_facts(system))
    elif path is not None:
        declaration = load_declaration(path)
        report = screener.screen(
            declaration.system, declaration_path=declaration.path, line_of=declaration.line_of
        )
    else:
        raise InputError(
            "in options",
            "there is nothing to screen",
            'pass a system.yaml path, or --describe "<text>" with some text.',
        )
    return report, resolved


@app.command()
def screen(
    path: Path | None = typer.Argument(None, help="Path to system.yaml.", readable=False),
    describe: str | None = typer.Option(
        None,
        "--describe",
        "-d",
        help=(
            "Preview from free text. Matches English keywords only and does not understand "
            "denials. Not for gating."
        ),
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write JSON report to file.", readable=False
    ),
    fail_on: str = typer.Option(
        "red",
        "--fail-on",
        help="Exit non-zero on this verdict or worse. Options: red, amber, none.",
    ),
    ruleset_path: Path | None = typer.Option(
        None, "--ruleset", help="Path to custom ruleset JSON.", readable=False
    ),
    quiet: bool = typer.Option(
        False,
        "--quiet",
        "-q",
        help="Suppress table output.",
    ),
) -> None:
    """Screen an AI system against Article 5 of the EU AI Act.

    Pass a system.yaml path or --describe. --describe gives a preview, never a complete screen.
    """
    report, resolved = _screen(path, describe, ruleset_path)
    if output is not None:
        write_text(output, json.dumps(report.model_dump(mode="json"), indent=2) + "\n")
        if not quiet:
            typer.echo(f"Report written to {plain(output)}")

    if quiet:
        print_ruleset_quiet(resolved)
    else:
        print_screening(report, resolved)

    verdict = report.summary.overall_verdict
    if fail_on == "red" and verdict == "red":
        raise typer.Exit(code=ExitCode.THRESHOLD_MET)
    if fail_on == "amber" and verdict in ("red", "amber"):
        raise typer.Exit(code=ExitCode.THRESHOLD_MET)
