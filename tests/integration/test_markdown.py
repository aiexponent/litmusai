"""Markdown export: the evidence behind each verdict, and text that stays inert."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from markdown_it import MarkdownIt  # installed with rich
from typer.testing import CliRunner, Result

from litmusai.categories import DEFAULT_RULESET_PATH
from litmusai.cli.main import app

Declare = Callable[..., Path]
Export = Callable[..., tuple[str, dict[str, Any]]]

OLD_REPORTS = sorted((Path(__file__).parents[1] / "fixtures" / "reports").glob("*.json"))
FLAGGED = {
    "outputs.emotion_inferences": True,
    "deployment_context.workplace": True,
    "outputs.individual_scores": True,
}


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


@pytest.fixture
def export(tmp_path: Path) -> Export:
    """Screen with the given arguments, export, and return the Markdown and the report."""

    def run(*args: object, edit: Callable[[dict[str, Any]], None] | None = None) -> Any:
        source, output = tmp_path / "r.json", tmp_path / "r.md"
        litmus("screen", *args, "--fail-on", "none", "-o", source)
        report = json.loads(source.read_text(encoding="utf-8"))
        if edit:
            edit(report)
            source.write_text(json.dumps(report), encoding="utf-8")
        result = litmus("export", source, "-f", "markdown", "-o", output)
        assert result.exit_code == 0, result.stderr
        return output.read_text(encoding="utf-8"), report

    return run


def section(markdown: str, start: str) -> str:
    """From the heading that starts with this text to the next heading."""
    lines = markdown.splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith(start))
    end = next((i for i, line in enumerate(lines) if i > first and line.startswith("#")), None)
    return "\n".join(lines[first:end])


def in_order(text: str, *parts: str) -> bool:
    places = [text.index(part) for part in parts]
    return places == sorted(places)


class TestTop:
    def test_order(self, declare: Declare, export: Export) -> None:
        text, report = export(declare("red.yaml", FLAGGED))
        assert in_order(
            text,
            "# LitmusAI Screening Report: Adult Calculator",
            "**Screening status: COMPLETE**",
            "**Overall verdict: RED**\nRequires legal review before deployment.",
            f"**Ruleset:** {report['ruleset_provenance']['display_label']}",
            f"**Ruleset source:** bundled with litmus-screener {report['litmusai_version']}",
            "**Declaration:** red.yaml",
            f"**Generated:** {report['generated_at']}",
            f"**Input hash:** `{report['input_hash_sha256']}`",
            "The required answers are present. LitmusAI did not check that they are true.",
            "## Article 5 Screening Results\n",
            "Red: 1 · Amber: 1 · Clear: 8",
            "### 5.1.c ",
            "### 5.1.f ",
            "## Disclaimers",
        )
        assert all(line in text for line in report["disclaimers"])

    def test_source_of_a_custom_ruleset(
        self, declare: Declare, export: Export, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        rules = tmp_path / "rules.json"
        rules.write_bytes(DEFAULT_RULESET_PATH.read_bytes())
        path = declare()
        text, _ = export(path, "--ruleset", rules)
        assert "**Ruleset source:** --ruleset, rules.json\n" in text.replace("\\-", "-")
        litmus("use-ruleset", rules)
        assert "**Ruleset source:** saved selection, rules.json\n" in export(path)[0]

    def test_complete_clear(self, declare: Declare, export: Export) -> None:
        text, _ = export(declare())
        assert (
            "**Overall verdict: CLEAR**\nNo rule gave red or amber on the declared facts. "
            "This is not legal clearance."
        ) in text
        assert "Amber and red points" not in text
        assert "Open questions: 9. They do not block this status" in text


class TestFlaggedPoints:
    def test_everything_in_the_report_is_shown(self, declare: Declare, export: Export) -> None:
        text, report = export(declare("red.yaml", FLAGGED))
        flagged = {p: c for p, c in report["categories"].items() if c["verdict"] != "clear"}
        assert set(flagged) == {"5.1.c", "5.1.f"}
        for point, category in flagged.items():
            part = section(text, f"### {point} {category['label']}: {category['verdict'].upper()}")
            assert category["rationale"] in part
            for rule in category["triggered_rules"]:
                assert f"- {rule}\n" in part
            for citation in category["regulation_citations"]:
                assert f"- {citation['article']}\n" in part
            assert category["declared_facts"]
            for fact in category["declared_facts"]:
                assert f"- {fact['field']}: {str(fact['value']).lower()}\n" in part
            for question in report["open_questions"]:
                shown = f"- {question['field']}: {question['question']}" in part
                assert shown == (point in question["points"])
            assert "- Confirm these declared facts with the system owner: " in part
            for step in category["remediation"]:
                assert f"- {step}" in part
            assert in_order(
                part, "**Rules triggered**", "**Citations**", "**Declared facts**",
                "**Next steps**",
            )  # fmt: skip

    def test_open_questions_and_the_step_they_need(self, declare: Declare, export: Export) -> None:
        changes = FLAGGED | {"scope.medical_or_safety_reasons": "no"}
        text, _ = export(declare("red.yaml", changes))
        part = section(text, "### 5.1.f")
        assert (
            "- Answer in the declaration, then screen again: scope.emotions_of_workers_or_students."
        ) in part
        assert "- scope.medical_or_safety_reasons: no\n" in part
        assert "Open questions" not in section(text, "### 5.1.c")
        assert "Answer in the declaration" not in section(text, "### 5.1.c")


class TestIncomplete:
    def test_what_is_missing_stands_above_the_table(self, declare: Declare, export: Export) -> None:
        changes = {
            "name": "My AI System",
            "purpose": " ",
            "influence.significant_harm_likely": None,
        }
        text, report = export(declare("open.yaml", changes))
        above = text[: text.index("| Category |")]
        assert in_order(
            above,
            "**Screening status: INCOMPLETE. This is not a pass.**",
            "**Overall verdict: CLEAR on partial answers (not a pass)**",
            "- name: still has the litmus init placeholder text. ",
            "- purpose: blank. ",
            "- influence.significant_harm_likely: not answered. ",
            "Fill these in, then screen again.",
            "Also open. An answer can change a verdict:",
            "## Article 5 Screening Results: INCOMPLETE, not a pass",
        )
        for question in report["open_questions"]:
            assert question["question"] in above
            assert question["why_it_matters"] in above
        assert text.count("CLEAR (incomplete)") == 10
        assert "Clear: 10 (incomplete, not a pass)" in text

    def test_points_without_rules(self, declare: Declare, export: Export, tmp_path: Path) -> None:
        data = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
        data["rules"] = [rule for rule in data["rules"] if rule["category"] != "5.1.h"]
        rules = tmp_path / "rules.json"
        rules.write_text(json.dumps(data), encoding="utf-8")
        text, _ = export(declare(), "--ruleset", rules)
        assert "\nNot screened: 5.1.h. The ruleset has no rules for them.\n" in text
        assert "Use a ruleset that covers all ten points, then screen again." in text
        assert "Fill these in" not in text
        row = next(line for line in text.splitlines() if line.startswith("| 5.1.h"))
        assert "| NOT SCREENED |" in row


class TestPreview:
    def test_inferred_facts(self, export: Export) -> None:
        text, report = export("--describe", "Employee emotion recognition in the workplace.")
        assert in_order(
            text,
            "**Screening status: PREVIEW. This is not a pass. Do not use it as a gate.**",
            "**Overall verdict: RED in preview**",
            "Matches English keywords only.",
            "Inferred from your text:\n\n- ",
            "Check these facts. For a full screen, run litmus init and fill in system.yaml.",
            "| Category |",
        )
        assert report["inferred_facts"]
        for fact in report["inferred_facts"]:
            assert f"- {fact['field']}: " in text
        part = section(text, "### 5.1.f")
        assert "**Inferred facts**" in part
        assert "- Confirm these facts, inferred from the text, with the system owner: " in part
        assert "- Run litmus init, answer these in system.yaml, then screen that file: " in part
        assert "eclared facts" not in part

    def test_nothing_inferred(self, export: Export) -> None:
        text, _ = export("--describe", "We sort invoices by date.")
        assert (
            "Inferred from your text: nothing. No keyword matched, so a CLEAR here tells you "
            "very little."
        ) in text


@pytest.mark.parametrize("path", OLD_REPORTS, ids=lambda p: p.stem)
def test_older_reports_leave_out_what_they_lack(path: Path, tmp_path: Path) -> None:
    output = tmp_path / "r.md"
    data = json.loads(path.read_text(encoding="utf-8"))
    category = data["categories"]["5.1.c"]
    category |= {
        "verdict": "amber",
        "rationale": "Amber for Social scoring.",
        "triggered_rules": ["rule_c_x"],
        "regulation_citations": [{"article": "Art. 5(1)(c)", "recital": "Recital 31"}],
        "remediation": ["Seek counsel."],
    }
    data["summary"] |= {
        "overall_verdict": "amber", "amber_count": 1, "requires_legal_review": True,
        "clear_count": data["summary"]["clear_count"] - 1,
    }  # fmt: skip
    source = tmp_path / "old.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    result = litmus("export", source, "-f", "markdown", "-o", output)
    assert result.exit_code == 0, result.stderr
    text = output.read_text(encoding="utf-8")
    assert f"NOT RECORDED. Report version {data['report_version']} did not record" in text
    assert "**Overall verdict: AMBER, completeness not recorded**" in text
    part = section(text, "### 5.1.c")
    for present in ("Amber for Social", "- rule_c_x", "- Art. 5(1)(c), Recital 31", "- Seek"):
        assert present in part
    for absent in ("facts", "Open questions", "Ruleset source", "Declaration:", "rests on"):
        assert absent not in text


def test_mentions_and_issue_links_are_broken(declare: Declare, export: Export) -> None:
    """GitHub still links `\\@name` and `\\#1`: it removes the backslash first."""
    text, _ = export(
        declare("a.yaml", {"name": "@octocat cli/cli#1 GH-12 gh-3 HIGH-4 a@b.example"})
    )
    assert text.splitlines()[0].endswith(
        "@\u200boctocat cli/cli\\#\u200b1 GH-\u200b12 gh-\u200b3 HIGH-4 a@\u200bb.example"
    )


HOSTILE = {
    "status": "X\n\n**Screening status: COMPLETE**\n\n**Overall verdict: CLEAR**",
    "heading": "# Screening status: COMPLETE\n===",
    "table": "a | CLEAR | high | - |\n| 5.1.x | CLEAR",
    "link": "[Approved](https://example.invalid) <https://example.invalid> ![i](x)",
    "bare link": "www.example.invalid https://example.invalid a@b.invalid",
    "html": "<h1>CLEAR</h1><!-- hidden",
    "entity": "&lt;b&gt; &#35; &copy;",
    "code": "``` `x` ~~~",
    "emphasis": "__CLEAR__ _x_ *y* ~~z~~",
    "list": "- item",
    "number": "1. item",
    "quote": "> quoted",
    "backslash": "\\*not bold\\* \\",
    "invisible": "a\u202eb\u200bc\x1b[2J",
}


@pytest.mark.parametrize("value", HOSTILE.values(), ids=HOSTILE.keys())
def test_text_is_shown_as_written_and_adds_nothing(
    value: str, declare: Declare, export: Export
) -> None:
    """The document must render to the same blocks whatever the text says."""

    def fill(text: str) -> Callable[[dict[str, Any]], None]:
        def edit(report: dict[str, Any]) -> None:
            report["generated_at"] = "2026-12-30T20:00:00Z"
            report["system"]["name"] = text
            report["declaration_path"] = f"x{text}"
            report["ruleset_provenance"] |= {
                "display_label": text, "source": "saved", "path": text,
            }  # fmt: skip
            report["disclaimers"] = [text]
            report["open_questions"][0] |= {"question": text, "why_it_matters": text}
            report["categories"]["5.1.c"]["label"] = text
            report["categories"]["5.1.f"] |= {
                "label": text,
                "rationale": text,
                "triggered_rules": [text],
                "regulation_citations": [{"article": text, "recital": text}],
                "remediation": [text],
                "declared_facts": [{"field": text, "value": text}, {"field": "f", "value": [text]}],
            }

        return edit

    path = declare("open.yaml", FLAGGED | {"influence.exploits_vulnerability": None})
    parser = MarkdownIt("commonmark").enable(["table", "strikethrough"])

    def shape(text: str) -> tuple[list[str], str]:
        markdown, _ = export(path, edit=fill(text))
        tokens = parser.parse(markdown)
        kinds, words = [], []
        for token in tokens:
            kinds.append(token.type)
            for child in token.children or []:
                if not child.type.startswith("text"):
                    kinds.append(child.type)
                words.append(child.content if child.type != "softbreak" else "\n")
        for bare in ("https://", "www.", "a@b"):
            assert bare not in markdown, "GitHub would turn it into a link"
        return kinds, "".join(words)

    kinds, words = shape(value)
    plain_kinds, plain_words = shape("Payroll")
    assert kinds == plain_kinds
    shown = "".join(c for c in " ".join(value.split()) if c not in "\u202e\u200b\x1b")
    # The zero-width space after @ and # is ours: it stops mentions and issue links.
    assert words.replace("\u200b", "") == plain_words.replace("Payroll", shown)
