"""litmus portfolio: batch screening of multiple system.yaml files (FR-7, US-06)."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import typer
from rich.table import Table

from litmusai import __version__
from litmusai.cli.main import app
from litmusai.cli.render import (
    ReportCommand,
    ReportFile,
    console,
    print_line,
    print_ruleset,
    safe,
    styled,
    verdict_style,
)
from litmusai.declarations import load_declaration
from litmusai.engine.screener import Provenance, Screener
from litmusai.errors import InputError, LitmusError, RuleEvaluationError
from litmusai.files import list_folder, path_text
from litmusai.models.portfolio import (
    FailedFile,
    FileError,
    PortfolioCounts,
    PortfolioReport,
    ScreenedFile,
)
from litmusai.rulesets import resolve_ruleset
from litmusai.status import system_verdict
from litmusai.wording import plain

_NARROWEST_TABLE = 48  # below this the table would cut a status or a verdict off


def _declarations(folder: Path) -> list[Path]:
    """Every .yaml and .yml file directly in the folder, by name.

    Not `is_file()`: a link whose target is gone must be reported, not skipped.
    """
    files = [
        entry
        for entry in list_folder(folder)
        if entry.name.lower().endswith((".yaml", ".yml")) and not os.path.isdir(entry)  # noqa: PTH112
    ]
    if not files:
        raise InputError(
            f"reading {folder}",
            "no .yaml or .yml files found",
            "pass the folder that holds the declarations.",
        )
    return files


def _screen(screener: Screener, path: Path) -> ScreenedFile | FailedFile:
    name = path_text(path.relative_to(path.parent))
    try:
        declaration = load_declaration(path)
        report = screener.screen(
            declaration.system, declaration_path=declaration.path, line_of=declaration.line_of
        )
    except LitmusError as exc:
        # The context of any other error is the path, which `name` already gives.
        rule = f"{exc.context}: " if isinstance(exc, RuleEvaluationError) else ""
        error = FileError(
            message=plain(f"{rule}{exc.problem}"),
            fix=plain(exc.fix),
            details=[plain(detail) for detail in exc.details],
        )
        return FailedFile(path=name, error=error)
    return ScreenedFile(path=name, report=report)


def _problem(error: FileError) -> str:
    """The problem, its first detail and how many more there are."""
    text = ": ".join([error.message, *error.details[:1]])
    more = len(error.details) - 1
    return f"{text} (and {more} more)" if more > 0 else text


def _cells(file: ScreenedFile | FailedFile) -> tuple[str, str, str, str]:
    """File, system, status and verdict, as Rich markup."""
    if isinstance(file, FailedFile):
        return safe(file.path), "-", "[red]FAILED[/red]", safe(_problem(file.error))
    report = file.report
    return (
        safe(file.path),
        safe(report.system.name),
        (report.summary.screening_status or "").upper(),
        styled(system_verdict(report), verdict_style(report, report.summary.overall_verdict)),
    )


def _print_files(portfolio: PortfolioReport) -> None:
    rows = [_cells(file) for file in portfolio.files]
    if console.width < _NARROWEST_TABLE:
        for path, _, status, verdict in rows:
            print_line(f"{path}: {status}, {verdict}")
        return
    table = Table(title="Portfolio Screening", show_lines=True)
    table.add_column("File", style="bold", overflow="fold", min_width=8)
    # Whole system names, unless that would push the verdicts out of a narrow terminal.
    if console.width >= 79:  # 80, less the one Rich keeps free on some Windows consoles
        table.add_column("System", style="dim", no_wrap=True, max_width=40)
    else:
        table.add_column("System", style="dim", overflow="fold")
    table.add_column("Status", justify="center", no_wrap=True, min_width=len("INCOMPLETE"))
    table.add_column("Verdict", justify="center", overflow="fold", min_width=8)
    for row in rows:
        table.add_row(*row)
    console.print(table)


def _print_counts(portfolio: PortfolioReport) -> None:
    counts = portfolio.counts
    passed = sum(
        isinstance(file, ScreenedFile)
        and file.report.summary.overall_verdict == "clear"
        and file.report.summary.screening_status == "complete"
        for file in portfolio.files
    )
    print_line(
        f"Files: {counts.total}. Complete: {counts.complete}. "
        f"Incomplete: {counts.incomplete}. Failed: {counts.errors}."
    )
    print_line(
        f"Red: {counts.red}. Amber: {counts.amber}. Clear and complete: {passed}. "
        f"Clear but incomplete: {counts.clear - passed}."
    )


@app.command(
    cls=ReportCommand,
    epilog="Exit codes: 0 every file was processed; 2 error, or a file could not be screened",
)
def portfolio(
    directory: Path = typer.Argument(
        ..., help="Folder with the declarations. Subfolders are not scanned.", readable=False
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write portfolio JSON report.", readable=False
    ),
    ruleset_path: Path | None = typer.Option(
        None, "--ruleset", help="Path to custom ruleset JSON.", readable=False
    ),
) -> None:
    """Screen every .yaml and .yml file in a folder. Does not go into subfolders.

    litmus portfolio is a report, not a gate. It exits 0 when every file was processed, whatever
    the verdicts, so read each file's status and verdict.
    """
    with ReportFile(output) as target:
        resolved = resolve_ruleset(ruleset_path)
        screener = Screener(
            resolved.ruleset, Provenance(resolved.source, resolved.report_path, resolved.bundled)
        )
        files = [_screen(screener, path) for path in _declarations(directory)]
        result = PortfolioReport(
            litmusai_version=__version__,
            generated_at=datetime.now(tz=UTC),
            ruleset=screener.provenance(),
            counts=PortfolioCounts.of(files),
            files=files,
        )
        target.write(json.dumps(result.model_dump(mode="json"), indent=2) + "\n")

    print_ruleset(resolved)
    _print_files(result)
    _print_counts(result)
    if output is not None:
        typer.echo(f"Portfolio report written to {plain(output)}")

    failed = [file for file in files if isinstance(file, FailedFile)]
    if failed:
        raise InputError(
            f"in folder {directory}",
            f"{len(failed)} of {len(files)} files could not be screened",
            "correct the files listed below, then run again.",
            [f"{file.path}: {_problem(file.error)}" for file in failed],
        )
