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
from litmusai.files import repository_path
from litmusai.reports import LoadedReport, load_report
from litmusai.wording import plain, unchecked_signature_note

_FORMATS = ("json", "markdown", "sarif")
_NO_LOCATION = (
    "This report has no declaration path, so the SARIF results have no location. GitHub code "
    "scanning may reject the file. Pass --source-path, or screen again with this version."
)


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


def _checked_source_path(path: Path | None, fmt: str) -> str | None:
    if path is None:
        return None
    if fmt != "sarif":
        raise InputError(
            "in options",
            "--source-path only applies to SARIF",
            "leave it out, or pass --format sarif.",
        )
    if path.is_dir():
        raise InputError(
            "in options", f"--source-path {path} is a folder", "pass the path of the declaration."
        )
    return repository_path(path)


def _converted(loaded: LoadedReport, fmt: str, source_path: str | None) -> tuple[str, str | None]:
    """The text to write, and what to say about it on stderr."""
    if fmt == "markdown":
        return to_markdown(loaded.report), None
    if fmt == "json":
        # The stored record stays as it is; editing evidence would be worse.
        return json.dumps(loaded.data, indent=2) + "\n", unchecked_signature_note(loaded.data)
    sarif = to_sarif(loaded.report, source_path)
    no_location = any("locations" not in result for result in sarif["runs"][0]["results"])
    return json.dumps(sarif, indent=2) + "\n", _NO_LOCATION if no_location else None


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
    source_path: Path | None = typer.Option(
        None,
        "--source-path",
        help=(
            "SARIF only: the declaration the results point at. Needed for previews and for "
            "reports from before 1.3, which do not record it."
        ),
        readable=False,
    ),
) -> None:
    """Export a screening report to JSON, Markdown, or SARIF.

    The input must be a report of version 1.0 to 1.3. Anything else exits 2 and writes nothing.
    """
    with ReportFile(output) as file:
        fmt = _checked_format(fmt)
        source = _checked_source_path(source_path, fmt)
        text, note = _converted(load_report(report_path), fmt, source)
        file.write(text)

    if note is not None:
        typer.echo(note, err=True)
    typer.echo(f"Exported to {plain(output)} ({fmt})")
