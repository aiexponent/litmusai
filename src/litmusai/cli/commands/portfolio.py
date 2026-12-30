"""litmus portfolio: batch screening of multiple system.yaml files (FR-7, US-06)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app
from litmusai.declarations import load_declaration
from litmusai.engine.screener import Screener
from litmusai.errors import InputError, LitmusError
from litmusai.files import write_text
from litmusai.rulesets import load_ruleset
from litmusai.wording import plain

console = Console()


@app.command()
def portfolio(
    directory: Path = typer.Argument(..., help="Directory containing system.yaml files."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write portfolio JSON report."),
    ruleset_path: Path | None = typer.Option(
        None, "--ruleset", help="Path to custom ruleset JSON."
    ),
) -> None:
    """Screen all system.yaml files in a directory."""
    screener = Screener(load_ruleset(ruleset_path or DEFAULT_RULESET_PATH))

    if not directory.is_dir():
        raise InputError(f"reading {directory}", "folder not found", "pass a folder.")
    yaml_files = sorted(directory.glob("*.yaml")) + sorted(directory.glob("*.yml"))
    if not yaml_files:
        raise InputError(
            f"reading {directory}",
            "no .yaml or .yml files found",
            "pass the folder that holds the declarations.",
        )

    results = []
    table = Table(title="Portfolio Screening", show_lines=True)
    table.add_column("File", style="bold")
    table.add_column("System", style="dim")
    table.add_column("Verdict", justify="center")
    table.add_column("Red", justify="center")
    table.add_column("Amber", justify="center")

    for yf in yaml_files:
        try:
            system = load_declaration(yf)
            report = screener.screen(system)
            verdict = report.summary.overall_verdict
            style = {"red": "bold red", "amber": "yellow", "clear": "green"}.get(verdict, "")
            table.add_row(
                yf.name,
                system.name,
                f"[{style}]{verdict.upper()}[/{style}]",
                str(report.summary.red_count),
                str(report.summary.amber_count),
            )
            results.append(json.loads(report.model_dump_json()))
        except LitmusError as exc:
            table.add_row(yf.name, "ERROR", f"[red]{escape(plain(exc.problem))}[/red]", "-", "-")

    console.print(table)

    if output:
        write_text(output, json.dumps(results, indent=2) + "\n")
        typer.echo(f"Portfolio report written to {output}")
