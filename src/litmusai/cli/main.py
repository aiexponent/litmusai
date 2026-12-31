"""LitmusAI CLI entry point: all commands registered here."""

from __future__ import annotations

import io
import re
import sys
import traceback
from typing import Any

import typer
from typer.core import TyperGroup

from litmusai import __version__
from litmusai.categories import ARTICLE_5_CATEGORIES
from litmusai.cli.render import no_report_when_refused
from litmusai.errors import ExitCode, InputError, LitmusError, notes
from litmusai.rulesets import resolve_ruleset
from litmusai.wording import SIGNATURE_NOT_CHECKED, plain, readable_name

EXIT_CODES = (
    "Exit codes: 0 threshold not met (not approval); 1 threshold met; 2 error; "
    "3 verify mismatch; 4 incomplete"
)
_ISSUES_URL = "https://github.com/aiexponent/litmusai/issues"
_LOWEST_TYPER = (0, 18)  # the floor in pyproject.toml


def _traceback_without(lines: list[str]) -> str:
    """The traceback, less the lines that are printed below it anyway."""
    kept = []
    for line in traceback.format_exc().splitlines():
        repeated = next((text for text in lines if line.endswith(text)), None)
        rest = line if repeated is None else line.removesuffix(repeated).rstrip(": ")
        if rest or repeated is None:
            kept.append(rest)
    return "\n".join(kept)


def _refuse_an_old_typer() -> None:
    """pip only warns when it puts an older typer beside an installed LitmusAI.

    With typer 0.12 and click 8.3 every command would print the version and exit 0,
    so this runs before typer reads the arguments.
    """
    version = getattr(typer, "__version__", None)
    found = re.match(r"(\d+)\.(\d+)", str(version))
    if found is None or (int(found[1]), int(found[2])) < _LOWEST_TYPER:
        problem = f"typer {version} is too old" if found else "the typer version is not readable"
        lowest = ".".join(map(str, _LOWEST_TYPER))
        raise InputError(
            "in the installation",
            f"{problem}, and LitmusAI needs {lowest} or newer",
            f'run pip install --upgrade "typer>={lowest}", then pip check.',
        )


class LitmusGroup(TyperGroup):
    """The one place where an error becomes a message and an exit code.

    `main` rather than `invoke`: eager options such as --version run while the
    arguments are parsed, before `invoke`.
    """

    show_traceback = False

    def main(self, *args: Any, **kwargs: Any) -> Any:
        if isinstance(sys.stdout, io.TextIOWrapper):
            # A name the output encoding lacks (cp1252 on Windows) prints escaped;
            # it must not turn a finished screen into an error.
            sys.stdout.reconfigure(errors="backslashreplace")
        try:
            _refuse_an_old_typer()
            return super().main(*args, **kwargs)
        except LitmusError as exc:
            self._fail(exc.lines(), exc.exit_code)
        except Exception as exc:
            # Python would exit 1 here, and 1 means "threshold met".
            message = plain(exc).rstrip(" .") or "no message"
            self._fail(
                [
                    f"Error: unexpected {type(exc).__name__}: {message}. "
                    f"Fix: run litmus --debug <command> and report it at {_ISSUES_URL}",
                    *notes(exc),
                ],
                ExitCode.ERROR,
            )

    def _main_shell_completion(self, *args: Any, **kwargs: Any) -> None:
        """No shell completion: it would end the process before the command runs.

        typer looks for a variable such as _LITMUS_COMPLETE here, whatever add_completion
        says. Up to typer 0.25 it then prints a script and exits 0.
        """

    def parse_args(self, ctx: Any, args: list[str]) -> list[str]:
        if not args:
            # click 8.1 exits 0 here, and also comes here for `litmus ./system.yaml`.
            typer.echo(ctx.get_help())
            ctx.exit(ExitCode.ERROR)
        with no_report_when_refused(args):  # an option before the command
            return super().parse_args(ctx, args)

    def resolve_command(self, ctx: Any, args: list[str]) -> Any:
        with no_report_when_refused(args):  # the name of the command
            return super().resolve_command(ctx, args)

    def _fail(self, lines: list[str], code: ExitCode) -> None:
        if self.show_traceback:
            typer.echo(_traceback_without(lines), err=True)
        for line in lines:
            typer.echo(line, err=True)
        sys.exit(code)


app = typer.Typer(
    name="litmus",
    cls=LitmusGroup,
    help=(
        "LitmusAI: Article 5 prohibited AI practice screener. "
        f"Screens the {len(ARTICLE_5_CATEGORIES)} categories of Article 5(1), "
        "points (a) to (h) plus (ba) and (bb) from Regulation (EU) 2026/1744."
    ),
    epilog=EXIT_CODES,
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)


def _version_callback(value: bool) -> None:
    """Package version, then the ruleset in use and its legal-review status (FR-10).

    The `ruleset_legal_status` line is required: the package version reflects
    API stability, and legal-review status rides on the ruleset.
    """
    if not value:
        return
    typer.echo(f"litmusai {__version__}")
    resolved = resolve_ruleset()
    ruleset = resolved.ruleset
    typer.echo(f"ruleset_version: {plain(ruleset.ruleset_version)}")
    if ruleset.signature is None:
        typer.echo("ruleset_legal_status: UNREVIEWED")
    else:
        signer = readable_name(ruleset.signature.signer_name)
        typer.echo("ruleset_legal_status: REVIEW DECLARED")
        typer.echo(f"ruleset_signer: {signer} (declared, identity unverified)")
        typer.echo(f"ruleset_note: {SIGNATURE_NOT_CHECKED}")
    typer.echo(f"ruleset_source: {plain(resolved.describe())}")
    raise typer.Exit()


def _debug_callback(ctx: typer.Context, value: bool) -> None:
    if isinstance(ctx.command, LitmusGroup):
        ctx.command.show_traceback = value


@app.callback()
def main(
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Print the Python traceback with an error. Goes before the command.",
        callback=_debug_callback,
        is_eager=True,
    ),
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="Show version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """LitmusAI: free, deterministic Article 5 screener.

    Not legal advice. Not a notified body.
    """


# Register commands: imported after app is defined to avoid circular imports.
import litmusai.cli.commands.debug as _debug  # noqa: F401, E402
import litmusai.cli.commands.diff_ruleset as _diff_ruleset  # noqa: F401, E402
import litmusai.cli.commands.export as _export  # noqa: F401, E402
import litmusai.cli.commands.init as _init  # noqa: F401, E402
import litmusai.cli.commands.portfolio as _portfolio  # noqa: F401, E402
import litmusai.cli.commands.ruleset_mgmt as _ruleset_mgmt  # noqa: F401, E402
import litmusai.cli.commands.screen as _screen  # noqa: F401, E402
import litmusai.cli.commands.verify as _verify  # noqa: F401, E402
