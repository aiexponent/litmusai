"""litmus screen: run Article 5 screening (FR-1 to FR-19, US-01, US-20)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from pydantic import ValidationError

from litmusai.cli.gate import FailOn, gate
from litmusai.cli.main import EXIT_CODES, app
from litmusai.cli.render import (
    ReportCommand,
    no_report_note,
    print_ruleset_quiet,
    print_screening,
)
from litmusai.declarations import load_declaration
from litmusai.engine.quickscreen import inferred_facts, quickscreen_to_system
from litmusai.engine.screener import Provenance, Screener
from litmusai.errors import InputError
from litmusai.files import write_text
from litmusai.models.report import ScreeningReport
from litmusai.models.system import SystemDescription
from litmusai.rulesets import ResolvedRuleset, resolve_ruleset
from litmusai.status import quiet_status
from litmusai.wording import plain


def _check_one_input(path: Path | None, describe: str | None) -> None:
    if path is not None and describe is not None:
        raise InputError(
            "in options",
            "a file and --describe were both given",
            "pass a file or --describe, not both.",
        )
    if path is None and not plain(describe or ""):
        raise InputError(
            "in options",
            "there is nothing to screen",
            'pass a system.yaml path, or --describe "<text>" with some text.',
        )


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
    _check_one_input(path, describe)
    resolved = resolve_ruleset(ruleset_path)
    screener = Screener(
        resolved.ruleset, Provenance(resolved.source, resolved.report_path, resolved.bundled)
    )
    if path is not None:
        declaration = load_declaration(path)
        report = screener.screen(
            declaration.system, declaration_path=declaration.path, line_of=declaration.line_of
        )
    else:
        system = _system_from_text(describe or "")
        report = screener.screen(system, inferred_facts=inferred_facts(system))
    return report, resolved


@app.command(cls=ReportCommand, epilog=EXIT_CODES)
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
    fail_on: FailOn = typer.Option(
        FailOn.red,
        "--fail-on",
        case_sensitive=False,
        help=(
            "Exit 1 on this verdict or worse, in any letter case. An incomplete screen exits 4 "
            "under red and amber. none always exits 0 once the screen has run."
        ),
    ),
    ruleset_path: Path | None = typer.Option(
        None, "--ruleset", help="Path to custom ruleset JSON.", readable=False
    ),
    quiet: bool = typer.Option(
        False,
        "--quiet",
        "-q",
        help=(
            "Print nothing on standard output. The ruleset goes to stderr, and so does the "
            "status unless it is complete."
        ),
    ),
) -> None:
    """Screen an AI system against Article 5 of the EU AI Act.

    Pass a system.yaml path or --describe. --describe gives a preview, never a complete screen.
    """
    writing = False
    try:
        report, resolved = _screen(path, describe, ruleset_path)
        if output is not None:
            writing = True
            write_text(output, json.dumps(report.model_dump(mode="json"), indent=2) + "\n")
    except Exception as exc:
        if output is not None:
            exc.add_note(no_report_note(output, writing=writing))
        raise

    if quiet:
        print_ruleset_quiet(resolved)
        status = quiet_status(report)
        if status is not None:
            typer.echo(plain(status), err=True)
    else:
        if output is not None:
            typer.echo(f"Report written to {plain(output)}")
        print_screening(report, resolved)

    raise typer.Exit(gate(report.summary.overall_verdict, report.summary.screening_status, fail_on))
