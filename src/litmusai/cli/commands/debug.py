"""litmus debug: print the rule-firing trace for a report (FR-33)."""

from __future__ import annotations

from pathlib import Path

import typer

from litmusai.cli.main import app
from litmusai.cli.render import print_line, print_verdict, safe, styled, verdict_style
from litmusai.reports import load_report
from litmusai.status import point_verdict, status_sentence
from litmusai.wording import stored_label


@app.command()
def debug(
    report_path: Path = typer.Argument(..., help="Path to a LitmusAI JSON report.", readable=False),
) -> None:
    """Print the full rule-firing trace for a screening report."""
    loaded = load_report(report_path)
    report = loaded.report

    print_line(f"[bold]{safe(status_sentence(report))}[/bold]")
    print_line(f"[bold]System:[/bold] {safe(report.system.name)}")
    print_line(f"[bold]Ruleset:[/bold] {safe(stored_label(loaded.data))}")
    print_verdict(report)
    print_line("")

    for point, category in report.categories.items():
        # ASCII "--" and "->": a Windows console on cp1252 cannot print a dash or an arrow.
        line = f"{point} -- {category.label} -> {point_verdict(report, point)}"
        print_line(styled(line, verdict_style(report, category.verdict) or "bold"))
        for rule_id in category.triggered_rules:
            print_line(f"  [dim]triggered:[/dim] {safe(rule_id)}")
        print_line(f"  [dim]rationale:[/dim] {safe(category.rationale)}")
        print_line("")
