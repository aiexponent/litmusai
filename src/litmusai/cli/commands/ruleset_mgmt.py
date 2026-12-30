"""BYO-ruleset management commands (FR-34, FR-35, FR-36)."""

from __future__ import annotations

from pathlib import Path

import typer

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app
from litmusai.cli.render import console, print_line, safe
from litmusai.engine.screener import UNREVIEWED_LABEL
from litmusai.errors import InputError
from litmusai.rulesets import load_ruleset, reset_selection, resolve_ruleset, save_selection


@app.command(name="use-ruleset")
def use_ruleset(
    path: Path | None = typer.Argument(None, help="Path to a custom ruleset JSON file."),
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
    if sig:
        console.print(f"[green]Active ruleset set:[/green] {ruleset.ruleset_version}")
        console.print(f"  Signed by: {sig.signer_name} ({sig.signed_date})")
    else:
        console.print(f"[yellow]Active ruleset set:[/yellow] {ruleset.ruleset_version}")
        console.print("  [dim]UNREVIEWED: no signature[/dim]")

    console.print(f"  Rules: {len(ruleset.rules)}")
    console.print(f"  Config saved to: {config}")


@app.command(name="verify-ruleset")
def verify_ruleset(
    path: Path = typer.Argument(..., help="Path to a ruleset JSON file to verify."),
) -> None:
    """Verify a ruleset's structure and optional signature."""
    ruleset = load_ruleset(path)

    console.print(f"[green]Schema valid:[/green] {ruleset.ruleset_version}")
    console.print(f"  Regulation: {ruleset.regulation}")
    console.print(f"  Rules: {len(ruleset.rules)}")

    if ruleset.signature:
        console.print(f"  Signer: {ruleset.signature.signer_name}")
        console.print(f"  Algorithm: {ruleset.signature.signature_algorithm}")
        console.print(f"  Signed: {ruleset.signature.signed_date}")
        console.print(
            "  [yellow]Note: cryptographic signature verification is a planned feature; "
            "this check is structural only.[/yellow]"
        )
        console.print(
            "  Signature status: [green]PRESENT[/green] (schema valid, crypto check pending)"
        )
    else:
        console.print("  Signature: [dim]UNSIGNED[/dim]")


@app.command(name="ruleset-info")
def ruleset_info(
    path: Path | None = typer.Argument(None, help="Path to a specific ruleset (or show active)."),
) -> None:
    """Show provenance of the active or specified ruleset."""
    resolved = resolve_ruleset(path)
    ruleset = resolved.ruleset

    console.print(f"[bold]Ruleset version:[/bold] {ruleset.ruleset_version}")
    console.print(f"[bold]Regulation:[/bold] {ruleset.regulation}")
    console.print(f"[bold]Effective date:[/bold] {ruleset.effective_date}")
    console.print(f"[bold]Total rules:[/bold] {len(ruleset.rules)}")

    source = str(path) if path is not None else resolved.describe()
    print_line(f"[bold]Source:[/bold] {safe(source)}")

    categories: dict[str, list[str]] = {}
    for rule in ruleset.rules:
        categories.setdefault(rule.category, []).append(rule.id)
    for cat_id in sorted(categories):
        console.print(f"  {cat_id}: {len(categories[cat_id])} rules")
    applies_later = sorted({r.applies_from for r in ruleset.rules if r.applies_from})
    for d in applies_later:
        later = sorted(r.category for r in ruleset.rules if r.applies_from == d)
        console.print(f"  Rules for {', '.join(dict.fromkeys(later))} apply from {d}")

    if ruleset.signature:
        console.print(f"[bold]Signer:[/bold] {ruleset.signature.signer_name}")
        console.print(f"[bold]Signed:[/bold] {ruleset.signature.signed_date}")
        console.print("[bold]Status:[/bold] [green]SIGNED[/green]")
    else:
        console.print(f"[bold]Status:[/bold] [yellow]{UNREVIEWED_LABEL}[/yellow]")
