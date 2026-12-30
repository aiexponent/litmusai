"""Terminal output shared by the commands."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from litmusai.rulesets import ResolvedRuleset
from litmusai.wording import plain

# emoji=False: a name such as "acme :warning:" prints as written.
console = Console(emoji=False)


def safe(value: object) -> str:
    """A value from a file, for use inside Rich markup: one line, printed as written."""
    return escape(plain(value))


def print_line(markup: str) -> None:
    """Print one line and never wrap it, so a long value cannot start a new line."""
    console.print(markup, soft_wrap=True, highlight=False)


def print_ruleset(resolved: ResolvedRuleset, label: str) -> None:
    print_line(f"[bold]Ruleset:[/bold] {safe(label)}")
    print_line(f"[bold]Ruleset source:[/bold] {safe(resolved.describe())}")


def print_ruleset_quiet(resolved: ResolvedRuleset) -> None:
    """The --quiet form, on stderr: standard output stays empty."""
    version = plain(resolved.ruleset.ruleset_version)
    typer.echo(f"Ruleset: {version} ({plain(resolved.describe())})", err=True)
