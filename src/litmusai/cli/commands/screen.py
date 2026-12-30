"""litmus screen: run Article 5 screening (FR-1 to FR-19, US-01, US-20)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from pydantic import ValidationError
from rich.table import Table

from litmusai.cli.main import app
from litmusai.cli.render import console, print_ruleset, print_ruleset_quiet
from litmusai.declarations import load_declaration
from litmusai.engine.screener import Provenance, Screener
from litmusai.errors import ExitCode, InputError
from litmusai.files import write_text
from litmusai.models.system import (
    DeploymentContext,
    GenerativeMedia,
    GenerativeMediaSafeguards,
    SubjectPopulation,
    SystemDescription,
    SystemInputs,
    SystemOutputs,
)
from litmusai.rulesets import ResolvedRuleset, resolve_ruleset
from litmusai.wording import plain

_VERDICT_STYLE = {
    "clear": "[green]CLEAR[/green]",
    "amber": "[yellow]AMBER[/yellow]",
    "red": "[bold red]RED[/bold red]",
}


def _quickscreen_to_system(describe: str) -> SystemDescription:
    """Build a SystemDescription from free text via keyword inference.

    A PM should be able to run
    `litmus screen --describe "a chatbot for mental health support for teenagers"`
    and get a meaningful verdict in 20 seconds without knowing YAML.
    """
    text = describe.lower()
    minors_words = ("teenager", "teens", "child", "children", "minor", "youth", "kid")

    # Population inference
    populations: list[str] = ["general_public"]
    if any(w in text for w in minors_words):
        populations = ["minors"]
    if (
        any(
            w in text
            for w in ("elderly", "disabled", "disability", "vulnerable", "low-income", "poverty")
        )
        and "persons_in_vulnerable_economic_situations" not in populations
    ):
        populations.append("persons_in_vulnerable_economic_situations")
    if (
        any(w in text for w in ("worker", "employee", "staff", "workplace"))
        and "workers" not in populations
    ):
        populations.append("workers")
    if (
        any(w in text for w in ("student", "school", "university", "classroom"))
        and "students" not in populations
    ):
        populations.append("students")

    # Input inference
    biometric = any(w in text for w in ("biometric", "fingerprint", "iris", "face scan"))
    facial = any(w in text for w in ("facial", "face recognition", "face detection", "face image"))
    emotion_input = any(w in text for w in ("emotion", "sentiment", "mood", "feeling", "affect"))
    behaviour = any(w in text for w in ("behaviour", "behavior", "engagement", "habit", "pattern"))
    scraped = any(w in text for w in ("scrape", "scraped", "crawl", "internet data", "web data"))
    freetext = any(
        w in text for w in ("chatbot", "chat", "prompt", "conversational", "generate text")
    )

    # Output inference
    scores = any(w in text for w in ("score", "scoring", "rating", "rank", "grade"))
    behaviour_pred = any(
        w in text
        for w in ("predict behaviour", "predict behavior", "engagement predict", "feed ranking")
    )
    criminal = any(w in text for w in ("criminal", "recidivism", "offend", "crime predict"))
    emotion_out = emotion_input
    sensitive = any(
        w in text for w in ("race", "ethnicity", "religion", "sexual orientation", "gender classif")
    )
    freetext_out = freetext

    # Context inference
    workplace = any(w in text for w in ("workplace", "office", "employee", "hr ", "human resource"))
    education = any(
        w in text for w in ("school", "education", "classroom", "university", "student")
    )
    public_space = any(
        w in text for w in ("public space", "street", "cctv", "surveillance", "public area")
    )
    realtime = any(w in text for w in ("real-time", "realtime", "live", "real time"))
    law_enforcement = any(w in text for w in ("police", "law enforcement", "security force"))
    healthcare = any(
        w in text for w in ("health", "medical", "clinical", "patient", "hospital", "icu")
    )
    financial = any(w in text for w in ("loan", "credit", "financial", "bank", "insurance"))

    # Social scoring inference (Art. 5(1)(c), litmusai#25): conduct outside the
    # service, and treatment in an unrelated context.
    social_behaviour = any(
        w in text
        for w in (
            "social media",
            "social behaviour",
            "social behavior",
            "social credit",
            "citizen score",
            "reputation score",
            "trustworthiness",
        )
    )
    unrelated_treatment = any(
        w in text
        for w in ("social credit", "citizen score", "unrelated context", "blacklist", "denylist")
    )

    # Generative media inference (Art. 5(1)(ba) and (bb)).
    intimate_intended = any(
        w in text for w in ("nudify", "undress", "strip clothes", "remove clothes", "porn")
    )
    realistic_media = intimate_intended or any(
        w in text
        for w in (
            "deepfake",
            "face swap",
            "face-swap",
            "voice clone",
            "voice cloning",
            "image generat",
            "video generat",
            "text-to-image",
            "text to image",
            "text-to-video",
            "text to video",
            "lip sync",
            "lip-sync",
            "synthetic media",
            "photo edit",
            "image edit",
            "avatar",
        )
    )
    identifiable = realistic_media and any(
        w in text
        for w in (
            "real people",
            "real person",
            "of people",
            "photos of",
            "photo of",
            "celebrit",
            "deepfake",
            "face swap",
            "face-swap",
            "voice clone",
            "voice cloning",
            "nudify",
            "undress",
            "likeness",
            "selfie",
        )
    )
    intimate_possible = realistic_media and (
        intimate_intended
        or any(
            w in text for w in ("nude", "intimate", "sexual", "explicit", "nsfw", "adult content")
        )
    )
    minors_possible = realistic_media and any(w in text for w in minors_words)
    # Safeguards are never inferred from free text. "without consent" contains
    # "consent", and "no content filter" contains "content filter"; a wrong
    # true here would turn a prohibited system Amber. Every safeguard flag
    # means "in place, in force and verifiable", which only the YAML path can
    # declare. Quick Screen therefore reports the unsafeguarded reading.

    return SystemDescription(
        name="Quick Screen",
        version="0.0.0",
        provider="Unknown",
        purpose=describe,
        system_description=describe,
        deployment_jurisdictions=["EU"],
        output_consumed_in_eu=True,
        subject_population=SubjectPopulation(categories=populations),
        inputs=SystemInputs(
            biometric=biometric,
            facial_images=facial,
            emotional_state_inference=emotion_input,
            behaviour_history=behaviour,
            social_behaviour_data=social_behaviour,
            scraped_internet_data=scraped,
            freetext_prompts=freetext,
        ),
        outputs=SystemOutputs(
            individual_scores=scores,
            behaviour_predictions=behaviour_pred,
            criminal_risk_predictions=criminal,
            emotion_inferences=emotion_out,
            sensitive_attribute_classifications=sensitive,
            freetext_generations=freetext_out,
            detrimental_treatment_unrelated_context=unrelated_treatment,
        ),
        generative_media=GenerativeMedia(
            realistic_media_generation=realistic_media,
            identifiable_persons=identifiable,
            intimate_depictions_possible=intimate_possible,
            intimate_depictions_intended=intimate_intended,
            minors_depictions_possible=minors_possible,
            safeguards=GenerativeMediaSafeguards(),
        ),
        deployment_context=DeploymentContext(
            workplace=workplace,
            education=education,
            public_space=public_space,
            real_time_operation=realtime,
            law_enforcement_use=law_enforcement,
            healthcare=healthcare,
            financial_services=financial,
        ),
    )


def _print_summary(report_data: dict, resolved: ResolvedRuleset) -> None:  # type: ignore[type-arg]
    summary = report_data["summary"]

    console.print()
    print_ruleset(resolved)
    console.print(f"[bold]Input hash:[/bold] {report_data['input_hash_sha256'][:16]}...")
    console.print()

    table = Table(title="Article 5 Screening Results", show_lines=True)
    table.add_column("Category", style="bold")
    table.add_column("Verdict", justify="center")
    table.add_column("Confidence", justify="center")
    table.add_column("Rules Triggered")

    for cat_id, cat in report_data["categories"].items():
        verdict_str = _VERDICT_STYLE.get(cat["verdict"], cat["verdict"])
        rules = ", ".join(cat["triggered_rules"]) if cat["triggered_rules"] else "-"
        table.add_row(
            f"{cat_id} {cat['label']}",
            verdict_str,
            cat["confidence"],
            rules,
        )

    console.print(table)
    console.print()

    overall_style = _VERDICT_STYLE.get(summary["overall_verdict"], summary["overall_verdict"])
    console.print(f"[bold]Overall verdict:[/bold] {overall_style}")
    console.print(
        f"  Red: {summary['red_count']} · Amber: {summary['amber_count']} · "
        f"Clear: {summary['clear_count']}"
    )
    if summary["requires_legal_review"]:
        console.print("[bold yellow]Requires legal review before deployment.[/bold yellow]")
    console.print()
    console.print("[dim]Not legal advice. Not a notified body.[/dim]")


@app.command()
def screen(
    path: Path | None = typer.Argument(None, help="Path to system.yaml.", readable=False),
    describe: str | None = typer.Option(
        None,
        "--describe",
        "-d",
        help="Quick screen from free text (no YAML needed).",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write JSON report to file.", readable=False
    ),
    fail_on: str = typer.Option(
        "red",
        "--fail-on",
        help="Exit non-zero on this verdict or worse. Options: red, amber, none.",
    ),
    ruleset_path: Path | None = typer.Option(
        None, "--ruleset", help="Path to custom ruleset JSON.", readable=False
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress table output."),
) -> None:
    """Screen an AI system against Article 5 of the EU AI Act."""
    resolved = resolve_ruleset(ruleset_path)
    screener = Screener(
        resolved.ruleset, Provenance(resolved.source, resolved.report_path, resolved.bundled)
    )

    if describe:
        try:
            system = _quickscreen_to_system(describe)
        except ValidationError as exc:
            raise InputError(
                "in options", "the --describe text is not valid UTF-8", "correct the text."
            ) from exc
        report = screener.screen(system)
    elif path is not None:
        declaration = load_declaration(path)
        report = screener.screen(
            declaration.system, declaration_path=declaration.path, line_of=declaration.line_of
        )
    else:
        raise InputError(
            "in options",
            "there is nothing to screen",
            'pass a system.yaml path, or --describe "<text>" with some text.',
        )

    report_data = json.loads(report.model_dump_json())

    if output:
        write_text(output, json.dumps(report_data, indent=2) + "\n")
        if not quiet:
            typer.echo(f"Report written to {plain(output)}")

    if quiet:
        print_ruleset_quiet(resolved)
    else:
        _print_summary(report_data, resolved)

    verdict = report.summary.overall_verdict
    if fail_on == "red" and verdict == "red":
        raise typer.Exit(code=ExitCode.THRESHOLD_MET)
    if fail_on == "amber" and verdict in ("red", "amber"):
        raise typer.Exit(code=ExitCode.THRESHOLD_MET)
