"""litmus export: export a screening report to different formats (FR-5, US-05)."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from litmusai.cli.main import app
from litmusai.errors import InputError
from litmusai.files import write_text
from litmusai.reports import load_report
from litmusai.wording import plain, unchecked_signature_note


@app.command(name="export")
def export_cmd(
    report_path: Path = typer.Argument(..., help="Path to a LitmusAI JSON report.", readable=False),
    output: Path = typer.Option(..., "--output", "-o", help="Output file path.", readable=False),
    fmt: str = typer.Option(
        "json",
        "--format",
        "-f",
        help="Output format: json, markdown, sarif.",
    ),
) -> None:
    """Export a screening report to JSON, Markdown, or SARIF."""
    fmt_clean = fmt.strip().lower()
    if fmt_clean == "pdf":
        raise InputError(
            "in options",
            "PDF export is not supported. Supported formats: json, markdown, sarif",
            "pass one of them with --format.",
        )
    if fmt_clean not in ("json", "markdown", "sarif"):
        raise InputError(
            "in options",
            f"Unknown format: '{fmt}'. Supported formats: json, markdown, sarif",
            "pass one of them with --format.",
        )

    loaded = load_report(report_path)
    if fmt_clean == "json":
        # The stored record stays as it is; editing evidence would be worse.
        text = json.dumps(loaded.data, indent=2) + "\n"
        note = unchecked_signature_note(loaded.data)
        if note:
            typer.echo(note, err=True)
    elif fmt_clean == "markdown":
        from litmusai.export.markdown_exporter import to_markdown

        text = to_markdown(loaded.report)
    else:
        from litmusai.export.sarif_exporter import to_sarif

        text = json.dumps(to_sarif(loaded.report), indent=2) + "\n"

    write_text(output, text)
    typer.echo(f"Exported to {plain(output)} ({fmt_clean})")
