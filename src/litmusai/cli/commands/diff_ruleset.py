"""`litmus diff-ruleset <old> <new>`: PRD FR-26.

Compares two ruleset JSON files and renders the structural diff. Default
output is a Rich console table optimised for human review; `--format json`
emits the `RulesetDiff` model verbatim for CI pipelines.

Exit codes:
    0  rulesets are identical
    1  differences found (use this in CI to gate ruleset changes)
    2  invalid input file (missing or malformed)
"""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from litmusai.cli.main import app
from litmusai.cli.render import console, safe
from litmusai.engine.diff import RulesetDiff, diff_rulesets
from litmusai.errors import RULESETS_DIFFER, ExitCode, InputError
from litmusai.rulesets import load_ruleset
from litmusai.wording import plain


def _truncate(value: object, limit: int = 60) -> str:
    text = plain(value) if value is not None else "(none)"
    if len(text) > limit:
        text = text[: limit - 3] + "..."
    return escape(text)


def _render_human(diff: RulesetDiff) -> None:
    """Rich console rendering of a `RulesetDiff`."""
    header = (
        f"[bold]Ruleset diff[/bold]\n"
        f"  old: {safe(diff.old_ruleset_version)}\n"
        f"  new: {safe(diff.new_ruleset_version)}"
    )
    console.print(Panel(header, expand=False))

    summary = Table(show_header=True, header_style="bold", title="Summary")
    summary.add_column("Section")
    summary.add_column("Count", justify="right")
    summary.add_row("Added rules", str(len(diff.added_rules)))
    summary.add_row("Removed rules", str(len(diff.removed_rules)))
    summary.add_row("Modified rules", str(len(diff.modified_rules)))
    summary.add_row("Unchanged rules", str(diff.unchanged_rule_count))
    summary.add_row("Metadata changes", str(len(diff.metadata_changes)))
    console.print(summary)

    if diff.metadata_changes:
        meta_table = Table(show_header=True, header_style="bold", title="Metadata changes")
        meta_table.add_column("Field")
        meta_table.add_column("Old")
        meta_table.add_column("New")
        for change in diff.metadata_changes:
            # A signer is never cut: the cut would remove "(declared)".
            limit = 10_000 if change.field == "signature_signer" else 60
            meta_table.add_row(
                change.field, _truncate(change.old, limit), _truncate(change.new, limit)
            )
        console.print(meta_table)

    if diff.added_rules:
        added_table = Table(show_header=True, header_style="bold", title="Added rules")
        added_table.add_column("Rule ID")
        added_table.add_column("Category")
        added_table.add_column("Verdict")
        added_table.add_column("Description")
        for rule in diff.added_rules:
            added_table.add_row(
                rule.id,
                rule.category,
                rule.verdict_if_triggered,
                _truncate(rule.description, 80),
            )
        console.print(added_table)

    if diff.removed_rules:
        removed_table = Table(show_header=True, header_style="bold", title="Removed rules")
        removed_table.add_column("Rule ID")
        removed_table.add_column("Category")
        removed_table.add_column("Verdict")
        removed_table.add_column("Description")
        for rule in diff.removed_rules:
            removed_table.add_row(
                rule.id,
                rule.category,
                rule.verdict_if_triggered,
                _truncate(rule.description, 80),
            )
        console.print(removed_table)

    if diff.modified_rules:
        for mod in diff.modified_rules:
            mod_table = Table(
                show_header=True,
                header_style="bold",
                title=f"Modified rule: {mod.id} ({mod.category})",
            )
            mod_table.add_column("Field")
            mod_table.add_column("Old")
            mod_table.add_column("New")
            for field_change in mod.changes:
                mod_table.add_row(
                    field_change.field,
                    _truncate(field_change.old),
                    _truncate(field_change.new),
                )
            console.print(mod_table)

    if not diff.has_changes:
        console.print("[green]No differences: rulesets are identical.[/green]")
    else:
        console.print(
            f"\n[bold]{diff.rule_change_total}[/bold] rule change(s) "
            f"+ {len(diff.metadata_changes)} metadata change(s).",
        )


@app.command(
    name="diff-ruleset",
    epilog="Exit codes: 0 the rulesets are the same; 1 the rulesets differ; 2 error",
)
def diff_ruleset_cmd(
    old: Path = typer.Argument(
        ..., help="Path to the older ruleset JSON file.", exists=False, readable=False
    ),
    new: Path = typer.Argument(
        ..., help="Path to the newer ruleset JSON file.", exists=False, readable=False
    ),
    output_format: str = typer.Option(
        "human",
        "--format",
        "-f",
        help="Output format: 'human' (rich console table) or 'json'.",
    ),
) -> None:
    """Compare two ruleset JSON files and report structural changes. Exits 1 when they differ."""
    if output_format not in ("human", "json"):
        raise InputError("in options", f"unknown --format {output_format!r}", "pass human or json.")

    diff = diff_rulesets(load_ruleset(old), load_ruleset(new))

    if output_format == "json":
        # json.dumps escapes everything outside ASCII: rulesets can hold control characters.
        typer.echo(json.dumps(diff.model_dump(mode="json"), indent=2))
    else:
        _render_human(diff)

    raise typer.Exit(code=RULESETS_DIFFER if diff.has_changes else ExitCode.OK)
