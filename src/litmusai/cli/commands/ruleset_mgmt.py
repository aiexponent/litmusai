"""BYO-ruleset management commands (FR-34, FR-35, FR-36)."""

from __future__ import annotations

from pathlib import Path

import typer

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app
from litmusai.cli.render import print_line, safe
from litmusai.errors import InputError
from litmusai.rulesets import (
    is_bundled_content,
    load_ruleset,
    reset_selection,
    resolve_ruleset,
    save_selection,
)
from litmusai.wording import REVIEW_DECLARED, UNREVIEWED_BUNDLED, UNREVIEWED_CUSTOM, readable_name


def _unreviewed(bundled: bool) -> str:
    return UNREVIEWED_BUNDLED if bundled else UNREVIEWED_CUSTOM


@app.command(name="use-ruleset")
def use_ruleset(
    path: Path | None = typer.Argument(
        None, help="Path to a custom ruleset JSON file.", readable=False
    ),
    reset: bool = typer.Option(
        False, "--reset", help="Remove the saved ruleset and use the bundled one again."
    ),
) -> None:
    """Save a custom ruleset as the one every command uses, or remove it with --reset."""
    if path is not None and reset:
        raise InputError("in options", "a path and --reset were both given", "pass one of them.")
    if path is None:
        if not reset:
            raise InputError("in options", "no ruleset was given", "pass a path, or --reset.")
        removed = reset_selection()
        version = load_ruleset(DEFAULT_RULESET_PATH).ruleset_version
        done = "Saved ruleset removed." if removed else "No ruleset was saved."
        typer.echo(f"{done} The bundled ruleset is active: {version}.")
        return

    ruleset = load_ruleset(path)
    config = save_selection(path)

    sig = ruleset.signature
    print_line(f"[yellow]Active ruleset set:[/yellow] {safe(ruleset.ruleset_version)}")
    if sig:
        print_line(
            f"  {REVIEW_DECLARED.capitalize()}. "
            f"Declared signer: {safe(readable_name(sig.signer_name))}, {safe(sig.signed_date)}"
        )
    else:
        print_line(f"  {_unreviewed(is_bundled_content(ruleset))}")

    print_line(f"  Rules: {len(ruleset.rules)}")
    print_line(f"  Config saved to: {safe(config)}")


@app.command(name="verify-ruleset")
def verify_ruleset(
    path: Path = typer.Argument(..., help="Path to a ruleset JSON file to check.", readable=False),
) -> None:
    """Check a ruleset's structure and rule expressions. Does not check signatures."""
    ruleset = load_ruleset(path)

    print_line(f"Schema valid: {safe(ruleset.ruleset_version)}")
    print_line(f"  Regulation: {safe(ruleset.regulation)}")
    print_line(f"  Rules: {len(ruleset.rules)}")

    if ruleset.signature:
        print_line(f"  Declared signer: {safe(readable_name(ruleset.signature.signer_name))}")
        print_line(f"  Declared date: {safe(ruleset.signature.signed_date)}")
        print_line(f"  Declared algorithm: {ruleset.signature.signature_algorithm}")
        print_line("  Signature block: present, not checked")
        print_line(f"  [yellow]Status: {REVIEW_DECLARED}[/yellow]")
    else:
        print_line("  Signature block: none")


@app.command(name="ruleset-info")
def ruleset_info(
    path: Path | None = typer.Argument(
        None, help="Path to a specific ruleset (or show active).", readable=False
    ),
) -> None:
    """Show provenance of the active or specified ruleset."""
    resolved = resolve_ruleset(path)
    ruleset = resolved.ruleset

    print_line(f"[bold]Ruleset version:[/bold] {safe(ruleset.ruleset_version)}")
    print_line(f"[bold]Regulation:[/bold] {safe(ruleset.regulation)}")
    print_line(f"[bold]Effective date:[/bold] {safe(ruleset.effective_date)}")
    print_line(f"[bold]Total rules:[/bold] {len(ruleset.rules)}")

    source = str(path) if path is not None else resolved.describe()
    print_line(f"[bold]Source:[/bold] {safe(source)}")

    categories: dict[str, list[str]] = {}
    for rule in ruleset.rules:
        categories.setdefault(rule.category, []).append(rule.id)
    for cat_id in sorted(categories):
        print_line(f"  {cat_id}: {len(categories[cat_id])} rules")
    applies_later = sorted({r.applies_from for r in ruleset.rules if r.applies_from})
    for d in applies_later:
        later = sorted(r.category for r in ruleset.rules if r.applies_from == d)
        print_line(f"  Rules for {', '.join(dict.fromkeys(later))} apply from {d}")

    if ruleset.signature:
        print_line(
            f"[bold]Declared signer:[/bold] {safe(readable_name(ruleset.signature.signer_name))}"
        )
        print_line(f"[bold]Declared date:[/bold] {safe(ruleset.signature.signed_date)}")
        print_line(f"[bold]Status:[/bold] [yellow]{REVIEW_DECLARED}[/yellow]")
    else:
        print_line(f"[bold]Status:[/bold] [yellow]{_unreviewed(resolved.bundled)}[/yellow]")
