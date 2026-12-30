"""litmus debug: print the rule-firing trace for a report (FR-33)."""

from __future__ import annotations

from pathlib import Path

import typer

from litmusai.cli.main import app
from litmusai.cli.render import console, print_line, safe
from litmusai.files import read_json
from litmusai.wording import stored_label


@app.command()
def debug(
    report_path: Path = typer.Argument(..., help="Path to a LitmusAI JSON report.", readable=False),
) -> None:
    """Print the full rule-firing trace for a screening report."""
    data = read_json(report_path)

    print_line(f"[bold]System:[/bold] {safe(data.get('system', {}).get('name', 'unknown'))}")
    print_line(f"[bold]Ruleset:[/bold] {safe(stored_label(data))}")
    console.print(
        f"[bold]Overall:[/bold] {safe(data.get('summary', {}).get('overall_verdict', '?'))}"
    )
    console.print()

    for cat_id, cat in data.get("categories", {}).items():
        verdict = cat.get("verdict", "?")
        style = {"red": "bold red", "amber": "yellow", "clear": "green"}.get(verdict, "bold")
        # ASCII "--" / "->" instead of unicode em-dash and arrow so output
        # is safe on Windows consoles still defaulting to cp1252 (rich
        # falls back to legacy_windows_render which raises
        # UnicodeEncodeError on non-cp1252 chars). Identical rendering on
        # UTF-8 terminals; no visual regression on macOS / Linux.
        console.print(
            f"[{style}]{safe(cat_id)} -- {safe(cat.get('label', ''))} -> {safe(verdict).upper()}[/{style}]",
        )
        if cat.get("triggered_rules"):
            for rule_id in cat["triggered_rules"]:
                console.print(f"  [dim]triggered:[/dim] {safe(rule_id)}")
        console.print(f"  [dim]rationale:[/dim] {safe(cat.get('rationale', ''))}")
        console.print()
