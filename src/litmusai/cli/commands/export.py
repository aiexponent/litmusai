"""litmus export: export a screening report to different formats (FR-5, US-05)."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from litmusai.cli.main import app
from litmusai.cli.render import ReportCommand, ReportFile
from litmusai.errors import InputError
from litmusai.export.markdown_exporter import to_markdown
from litmusai.export.sarif_exporter import to_sarif
from litmusai.reports import LoadedReport, load_report
from litmusai.wording import plain, unchecked_signature_note

_FORMATS = ("json", "markdown", "sarif")


def _checked_format(fmt: str) -> str:
    clean = fmt.strip().lower()
    if clean in _FORMATS:
        return clean
    problem = "PDF export is not supported" if clean == "pdf" else f"Unknown format: '{fmt}'"
    raise InputError(
        "in options",
        f"{problem}. Supported formats: {', '.join(_FORMATS)}",
        "pass one of them with --format.",
    )


def _converted(loaded: LoadedReport, fmt: str) -> str:
    if fmt == "markdown":
        return to_markdown(loaded.report)
    # The stored record stays as it is; editing evidence would be worse.
    data = loaded.data if fmt == "json" else to_sarif(loaded.report)
    return json.dumps(data, indent=2) + "\n"


@app.command(name="export", cls=ReportCommand)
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
    """Export a screening report to JSON, Markdown, or SARIF.

    The input must be a report of version 1.0 to 1.3. Anything else exits 2 and writes nothing.
    """
    with ReportFile(output) as file:
        fmt = _checked_format(fmt)
        loaded = load_report(report_path)
        file.write(_converted(loaded, fmt))

    if fmt == "json":
        note = unchecked_signature_note(loaded.data)
        if note:
            typer.echo(note, err=True)
    typer.echo(f"Exported to {plain(output)} ({fmt})")
