"""BYO-ruleset management commands (FR-34, FR-35, FR-36)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app
from litmusai.engine.screener import UNREVIEWED_LABEL
from litmusai.errors import InputError
from litmusai.files import write_text
from litmusai.rulesets import load_ruleset

console = Console()

_CONFIG_DIR = Path.home() / ".config" / "litmusai"
_ACTIVE_RULESET_FILE = _CONFIG_DIR / "active-ruleset.json"


@app.command(name="use-ruleset")
def use_ruleset(
    path: Path = typer.Argument(..., help="Path to a custom ruleset JSON file."),
) -> None:
    """Set a custom ruleset as the active ruleset for subsequent screenings."""
    ruleset = load_ruleset(path)

    try:
        _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise InputError(
            f"writing {_ACTIVE_RULESET_FILE}",
            f"the folder cannot be created ({exc.strerror})",
            "check that you may write to your home folder.",
        ) from exc
    write_text(_ACTIVE_RULESET_FILE, json.dumps({"path": str(path.resolve())}))

    sig = ruleset.signature
    if sig:
        console.print(f"[green]Active ruleset set:[/green] {ruleset.ruleset_version}")
        console.print(f"  Signed by: {sig.signer_name} ({sig.signed_date})")
    else:
        console.print(f"[yellow]Active ruleset set:[/yellow] {ruleset.ruleset_version}")
        console.print("  [dim]UNREVIEWED: no signature[/dim]")

    console.print(f"  Rules: {len(ruleset.rules)}")
    console.print(f"  Config saved to: {_ACTIVE_RULESET_FILE}")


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
    ruleset = load_ruleset(path or DEFAULT_RULESET_PATH)

    console.print(f"[bold]Ruleset version:[/bold] {ruleset.ruleset_version}")
    console.print(f"[bold]Regulation:[/bold] {ruleset.regulation}")
    console.print(f"[bold]Effective date:[/bold] {ruleset.effective_date}")
    console.print(f"[bold]Total rules:[/bold] {len(ruleset.rules)}")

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
