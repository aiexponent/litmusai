"""LitmusAI CLI entry point: all commands registered here."""

from __future__ import annotations

import sys
import traceback
from typing import Any

import typer
from typer.core import TyperGroup

from litmusai import __version__
from litmusai.categories import ARTICLE_5_CATEGORIES
from litmusai.errors import ExitCode, LitmusError
from litmusai.wording import plain

_ISSUES_URL = "https://github.com/aiexponent/litmusai/issues"


class LitmusGroup(TyperGroup):
    """The one place where an error becomes a message and an exit code.

    `main` rather than `invoke`: eager options such as --version run while the
    arguments are parsed, before `invoke`.
    """

    show_traceback = False

    def main(self, *args: Any, **kwargs: Any) -> Any:
        self.show_traceback = False
        try:
            return super().main(*args, **kwargs)
        except LitmusError as exc:
            self._fail(exc.lines(), exc.exit_code)
        except Exception as exc:
            # Python would exit 1 here, and 1 means "threshold met".
            message = plain(exc).rstrip(" .") or "no message"
            self._fail(
                [
                    f"Error: unexpected {type(exc).__name__}: {message}. "
                    f"Fix: run litmus --debug <command> and report it at {_ISSUES_URL}"
                ],
                ExitCode.ERROR,
            )

    def _fail(self, lines: list[str], code: ExitCode) -> None:
        if self.show_traceback:
            typer.echo(traceback.format_exc(), err=True)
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
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)


def _version_callback(value: bool) -> None:
    """Multi-line version output: package version + ruleset legal status (FR-10).

    The `ruleset_legal_status` line is required by the G6 ruling: package
    SemVer reflects API stability; legal-review status rides on a content
    identifier on every distribution surface, including this output.
    """
    if value:
        import json
        from pathlib import Path

        from litmusai.categories import DEFAULT_RULESET_PATH
        from litmusai.errors import RulesetError
        from litmusai.rulesets import load_ruleset

        # Active ruleset path: user-configured (litmus use-ruleset) or default
        active_config = Path.home() / ".config" / "litmusai" / "active-ruleset.json"
        bundled_default = DEFAULT_RULESET_PATH
        ruleset_path = bundled_default
        if active_config.exists():
            try:
                cfg = json.loads(active_config.read_text())
                candidate = Path(cfg.get("path", ""))
                if candidate.exists():
                    ruleset_path = candidate
            except (json.JSONDecodeError, OSError):
                # Malformed or unreadable user config: fall through to bundled default.
                ruleset_path = bundled_default

        try:
            ruleset = load_ruleset(ruleset_path)
        except RulesetError:
            # Never let a broken ruleset block --version output.
            typer.echo(
                f"litmusai {__version__}\n"
                f"ruleset_version: (unable to load active ruleset)\n"
                f"ruleset_legal_status: UNKNOWN",
            )
            raise typer.Exit() from None

        legal_status = "REVIEWED" if ruleset.signature is not None else "UNREVIEWED"
        signer_line = (
            f"\nruleset_signer: {ruleset.signature.signer_name}"
            if ruleset.signature is not None
            else ""
        )
        typer.echo(
            f"litmusai {__version__}\n"
            f"ruleset_version: {ruleset.ruleset_version}\n"
            f"ruleset_legal_status: {legal_status}"
            f"{signer_line}",
        )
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
