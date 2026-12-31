"""Terminal output shared by the commands."""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from typer.core import TyperCommand

from litmusai.errors import ExitCode
from litmusai.files import write_text
from litmusai.models.report import ScreeningReport
from litmusai.rulesets import ResolvedRuleset, selection_is_saved
from litmusai.status import count_line, point_verdict, results_title, status_block, verdict_lines
from litmusai.wording import plain

# Outside this range Rich prints nothing at all, or pads every line without end.
_USABLE_WIDTH = re.compile(r"0*([2-9]|[1-9][0-9]{1,2}|1000)")


def _ignore_an_unusable_width() -> None:
    """Drop such a COLUMNS value, for Typer's help and errors too: they read it as well."""
    if not _USABLE_WIDTH.fullmatch(os.environ.get("COLUMNS", "80")):
        del os.environ["COLUMNS"]


_ignore_an_unusable_width()

# emoji=False: a name such as "acme :warning:" prints as written. highlight=False:
# Rich would colour words by itself, green included.
console = Console(emoji=False, highlight=False)


def safe(value: object) -> str:
    """A value from a file, for use inside Rich markup: one line, printed as written."""
    return escape(plain(value))


def print_line(markup: str) -> None:
    """Print one line and never wrap it, so a long value cannot start a new line."""
    console.print(markup, soft_wrap=True)


def print_ruleset(resolved: ResolvedRuleset) -> None:
    print_line(f"[bold]Ruleset:[/bold] {safe(resolved.label)}")
    print_line(f"[bold]Ruleset source:[/bold] {safe(resolved.describe())}")


def print_ruleset_quiet(resolved: ResolvedRuleset) -> None:
    """The --quiet form, on stderr: standard output stays empty."""
    version = plain(resolved.ruleset.ruleset_version)
    typer.echo(f"Ruleset: {version} ({plain(resolved.describe())})", err=True)


def verdict_style(report: ScreeningReport, verdict: str) -> str:
    """The colour of a verdict. Green is for a complete screen only."""
    if verdict == "clear":
        return "green" if report.summary.screening_status == "complete" else ""
    return {"amber": "yellow", "red": "bold red"}[verdict]


def styled(text: str, style: str) -> str:
    return f"[{style}]{safe(text)}[/{style}]" if style else safe(text)


def print_verdict(report: ScreeningReport) -> None:
    line, *notes = verdict_lines(report)
    prefix, verdict = line.split(": ", 1)
    style = verdict_style(report, report.summary.overall_verdict)
    print_line(f"[bold]{prefix}:[/bold] {styled(verdict, style)}")
    for note in notes:
        indent = note[: len(note) - len(note.lstrip())]
        print_line(f"{indent}{safe(note)}")


_MARK_WIDTH = len("(incomplete)")
_NARROWEST_TABLE = 24  # below this the table would cut the verdicts off


def _results_table(report: ScreeningReport) -> Table:
    # fold: a narrow terminal wraps a cell; the default would cut it off.
    table = Table(title=results_title(report), show_lines=True)
    table.add_column("Category", style="bold", overflow="fold")
    table.add_column("Verdict", justify="center", overflow="fold", min_width=_MARK_WIDTH)
    table.add_column("Confidence", justify="center", overflow="fold")
    table.add_column("Rules Triggered", overflow="fold")
    for point, category in report.categories.items():
        table.add_row(
            safe(f"{point} {category.label}"),
            styled(point_verdict(report, point), verdict_style(report, category.verdict)),
            category.confidence,
            safe(", ".join(category.triggered_rules) or "-"),
        )
    return table


def print_screening(report: ScreeningReport, resolved: ResolvedRuleset) -> None:
    """One screen: the status stands above everything that shows a verdict."""
    console.print()
    print_ruleset(resolved)
    print_line(f"[bold]Input hash:[/bold] {report.input_hash_sha256[:16]}...")
    console.print()
    first, *rest = status_block(report, selection_saved=selection_is_saved())
    print_line(f"[bold]{safe(first)}[/bold]")
    for line in rest:
        indent = line[: len(line) - len(line.lstrip())]
        print_line(f"{indent}{safe(line)}")
    console.print()
    if console.width < _NARROWEST_TABLE:
        for point, category in report.categories.items():
            verdict = styled(point_verdict(report, point), verdict_style(report, category.verdict))
            print_line(f"{point}: {verdict}")
    else:
        console.print(_results_table(report))
    console.print()
    print_verdict(report)
    print_line(f"  {safe(count_line(report))}")
    console.print()
    print_line("[dim]Not legal advice. Not a notified body.[/dim]")


# ── When no report is written ──

_NO_REPORT = "No report was written."
# --output or -o, also after --quiet's letter: -o, -or.json, -qo.
_OUTPUT_OPTION = re.compile(r"--output(=|$)|-q*o")
_TAKES_A_VALUE = {"--describe", "-d", "--fail-on", "--ruleset", "--format", "-f", "--source-path"}


class ReportFile:
    """The file at --output. An error inside the `with` block says that no report was written.

    A file from an earlier run may be at that path, and must not be taken for this run's.
    """

    def __init__(self, path: Path | None) -> None:
        self._path = path
        self._writing = False

    def __enter__(self) -> ReportFile:
        return self

    def write(self, text: str) -> None:
        if self._path is not None:
            self._writing = True
            write_text(self._path, text)

    def __exit__(self, _: object, exc: BaseException | None, __: object) -> None:
        if exc is not None and self._path is not None:
            exc.add_note(self._note(self._path))

    def _note(self, path: Path) -> str:
        if not os.path.isfile(path):  # noqa: PTH113  (Path.is_file can raise)
            return _NO_REPORT
        if self._writing:
            # The write may have failed half way, over an earlier report.
            return f"No complete report was written. Do not use the file at {path}."
        return f"{_NO_REPORT} The file at {path} is not from this run."


def _asks_for_output(args: list[str]) -> bool:
    before = ["", *args]
    return any(
        _OUTPUT_OPTION.match(arg) and previous not in _TAKES_A_VALUE
        for previous, arg in zip(before, args, strict=False)
    )


@contextmanager
def no_report_when_refused(args: list[str]) -> Iterator[None]:
    """Says that no report was written when a command line that asks for one is refused."""
    given = list(args)
    try:
        yield
    except Exception as exc:
        # Not `except UsageError`: typer may bring its own copy of click.
        if getattr(exc, "exit_code", None) == ExitCode.ERROR and _asks_for_output(given):
            typer.echo(
                f"{_NO_REPORT} A file already at the --output path is not from this run.",
                err=True,
            )
        raise


class ReportCommand(TyperCommand):
    """A command with --output."""

    def parse_args(self, ctx: Any, args: list[str]) -> list[str]:
        with no_report_when_refused(args):
            return super().parse_args(ctx, args)
