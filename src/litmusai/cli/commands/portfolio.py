"""litmus portfolio: batch screening of multiple system.yaml files (FR-7, US-06)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.table import Table

from litmusai.cli.main import app
from litmusai.cli.render import console, print_ruleset, safe, styled, verdict_style
from litmusai.declarations import load_declaration
from litmusai.engine.screener import Provenance, Screener
from litmusai.errors import InputError, LitmusError
from litmusai.files import list_folder, write_text
from litmusai.rulesets import resolve_ruleset
from litmusai.status import system_verdict
from litmusai.wording import plain


def _one_cell(exc: LitmusError) -> str:
    """The problem, its first detail and how many more there are."""
    text = ": ".join([exc.problem, *exc.details[:1]])
    more = len(exc.details) - 1
    return f"{text} (and {more} more)" if more > 0 else text


@app.command()
def portfolio(
    directory: Path = typer.Argument(
        ..., help="Directory containing system.yaml files.", readable=False
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write portfolio JSON report.", readable=False
    ),
    ruleset_path: Path | None = typer.Option(
        None, "--ruleset", help="Path to custom ruleset JSON.", readable=False
    ),
) -> None:
    """Screen all system.yaml files in a directory."""
    resolved = resolve_ruleset(ruleset_path)
    screener = Screener(
        resolved.ruleset, Provenance(resolved.source, resolved.report_path, resolved.bundled)
    )

    entries = list_folder(directory)
    yaml_files = [
        entry for suffix in (".yaml", ".yml") for entry in entries if entry.suffix.lower() == suffix
    ]
    if not yaml_files:
        raise InputError(
            f"reading {directory}",
            "no .yaml or .yml files found",
            "pass the folder that holds the declarations.",
        )

    print_ruleset(resolved)

    results = []
    table = Table(title="Portfolio Screening", show_lines=True)
    table.add_column("File", style="bold", overflow="fold")
    # Whole system names, unless that would push the verdicts out of a narrow terminal.
    if console.width >= 80:
        table.add_column("System", style="dim", no_wrap=True, max_width=40)
    else:
        table.add_column("System", style="dim", overflow="fold")
    table.add_column("Verdict", justify="center", overflow="fold")
    table.add_column("Red", justify="center")
    table.add_column("Amber", justify="center")

    for yf in yaml_files:
        try:
            declaration = load_declaration(yf)
            report = screener.screen(
                declaration.system, declaration_path=declaration.path, line_of=declaration.line_of
            )
            table.add_row(
                safe(yf.name),
                safe(declaration.system.name),
                styled(
                    system_verdict(report), verdict_style(report, report.summary.overall_verdict)
                ),
                str(report.summary.red_count),
                str(report.summary.amber_count),
            )
            results.append(json.loads(report.model_dump_json()))
        except LitmusError as exc:
            table.add_row(safe(yf.name), "ERROR", f"[red]{safe(_one_cell(exc))}[/red]", "-", "-")

    console.print(table)

    if output:
        write_text(output, json.dumps(results, indent=2) + "\n")
        typer.echo(f"Portfolio report written to {plain(output)}")
