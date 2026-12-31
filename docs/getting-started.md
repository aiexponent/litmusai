# Getting Started with LitmusAI

This guide takes you from install to a complete screen of your own system. It shows what an incomplete screen looks like on the way, because that is what you get first.

Upgrading from 1.2.1 or earlier? Read the [migration notes](release-notes-v1.3.0.md#migration) first.

## Installation

```bash
pip install litmus-screener
litmus --version
```

```text
litmusai 1.3.0
ruleset_version: ruleset-2024-1689-v1.2
ruleset_legal_status: UNREVIEWED
ruleset_source: bundled with litmus-screener 1.3.0
```

The product brand is **LitmusAI**; the PyPI distribution name is `litmus-screener` (PEP 541 collision with an unrelated package on `litmus-ai` / `litmusai`). After install the CLI entry point is `litmus` and the Python module is `litmusai`.

Requires Python 3.11+. No API keys, no sign-ups. Installing needs a package index; screening makes no network calls.

## Full screen

### 1. Create a declaration

```bash
litmus init
```

```text
Created system.yaml. Edit it, then run: litmus screen system.yaml
```

`litmus init` writes a starter `system.yaml` in the current folder. `--output` chooses another path, and `--force` overwrites an existing file.

### 2. Screen the starter once

The starter describes no real system. Screen it before you edit it:

```bash
litmus screen system.yaml
echo $?
```

```text
Screening status: INCOMPLETE. This is not a pass.
  The verdict below rests on partial answers. Still needed:
    name: still has the litmus init placeholder text
    purpose: still has the litmus init placeholder text
    system_description: still has the litmus init placeholder text
    influence.subliminal_techniques: not answered
    influence.manipulative_or_deceptive_techniques: not answered
    influence.exploits_vulnerability: not answered
    influence.materially_distorts_behaviour: not answered
    influence.significant_harm_likely: not answered
  Fill these in, then screen again.
```

This is the middle of the output. The ruleset lines come before it. The open `scope` questions and the table of ten points come after it. Every row of the table reads `CLEAR (incomplete)`, and the run ends with:

```text
Overall verdict: CLEAR on partial answers (not a pass)
  Red: 0 · Amber: 0 · Clear: 10 (incomplete, not a pass)

Not legal advice. Not a notified body.
4
```

The exit code is `4`.

### 3. Fill in the declaration

Open `system.yaml`. The comments in the file say what each field and question means.

1. Replace `name`, `purpose` and `system_description` with your own text. Put your own values in `version`, `provider` and `deployer` too. The screen does not check those three, and the bundled rules do not read them.
2. Set the `true` or `false` facts under `inputs`, `outputs`, `deployment_context` and `generative_media` to what is true for your system. Do not delete a line. A fact that is not in the file makes the screen incomplete.
3. Give `subject_population.categories` at least one entry: the people the results are about, not the people who operate the system. Use `other` when the results are not about people.
4. Answer all five `influence` questions with `yes`, `no` or `not_sure`. They belong to points (a) and (b) of Article 5(1). If you do not know, answer `not_sure`, not `no`.
5. Answer the `scope` questions that concern your system, and leave the others at `not_answered`.

If your system infers emotions, set `outputs.emotion_inferences`. Point (f) reads that field only; `inputs.emotional_state_inference` alone does not trigger it.

A screen is incomplete when any of these is true:

- a fact under `inputs`, `outputs`, `deployment_context` or `generative_media` is not in the file, the `other:` lines included. The status block names it as `<field>: not in the file`, and the screen reads it as `false`;
- an `influence` question has the value `not_answered`, or its line is missing from the file;
- `name`, `purpose` or `system_description` still has the `litmus init` text, or holds only spaces;
- the ruleset in use has no rules for one of the ten points. The bundled ruleset covers all ten.

Unanswered `scope` questions do not make a screen incomplete, and neither does a missing `scope` block. The report lists them as open questions, because an answer can change a verdict. `deployer`, `mitigations` and `metadata` can be left out too.

A missing `name`, `version`, `provider`, `purpose`, `system_description`, `deployment_jurisdictions`, `output_consumed_in_eu` or `subject_population` is bad input, and the run stops with exit code `2`.

A question left with no value at all, such as `significant_harm_likely:` with nothing after the colon, is not an unanswered question. It is bad input, and the run stops with exit code `2`. So does an empty `name`, `purpose` or `system_description` (`""`).

Write plain YAML. LitmusAI refuses a declaration that repeats a key or uses a merge key (`<<`), an anchor or an alias, with exit code `2`. It also refuses a file larger than 1 MB, and a file with a character that changes the order text is shown in (U+202A to U+202E, U+2066 to U+2069). Text inside a text field is a note and is not read as an answer: `other: "dashboard, emotion_inferences: true"` does not set `emotion_inferences`.

### 4. Screen again

```bash
litmus screen system.yaml --output report.json
echo $?
```

For a system whose `influence` answers are all `no` and whose facts are all in the file and `false`, the status block reads:

```text
Screening status: COMPLETE
  The required answers are present. LitmusAI did not check that they are true.
  Open questions: 9. They do not block this status, but an answer can change a verdict:
```

The nine `scope` questions are listed under it. They do not block the status. When a point is amber or red, the Markdown report lists the open questions that belong to it. The run ends with:

```text
Overall verdict: CLEAR
  No rule gave red or amber on the declared facts. This is not legal clearance.
  Red: 0 · Amber: 0 · Clear: 10

Not legal advice. Not a notified body.
0
```

### 5. Export the report

```bash
litmus export report.json --output report.md --format markdown
litmus export report.json --output report.sarif --format sarif
```

The Markdown report puts the screening status, the verdict and the ruleset at the top. Each amber or red point gets a section with its rationale, rules, citations and the declared facts behind it.

## Screening status

| Status | Meaning |
|--------|---------|
| **COMPLETE** | The required answers are present. LitmusAI did not check that they are true. |
| **INCOMPLETE** | Required answers are missing, or the ruleset has no rules for some points. This is not a pass. |
| **PREVIEW** | The run used `--describe`. This is not a pass. Do not use it as a gate. |

The JSON report records it in `summary.screening_status` as `complete`, `incomplete` or `preview`.

## Verdicts

| Verdict | Meaning | Action |
|---------|---------|--------|
| **CLEAR** | No rule gave red or amber on the declared facts | Check that the status is COMPLETE and the answers are true, then keep the report. This is not legal clearance. |
| **AMBER** | Potential indicators, ambiguous | Get legal review before deployment |
| **RED** | System likely falls within a prohibition | Do not deploy without qualified counsel |

In an incomplete or preview run a clear point reads `CLEAR (incomplete)` or `CLEAR (preview)`. A point the ruleset has no rules for reads `NOT SCREENED`.

## Quick screen (preview)

```bash
litmus screen --describe "a chatbot for mental health support for teenagers"
```

```text
Screening status: PREVIEW. This is not a pass. Do not use it as a gate.
  Matches English keywords only. A denial such as "does not infer emotions" is not understood.
  Inferred from your text: subject_population.categories (minors), inputs.freetext_prompts, outputs.freetext_generations, deployment_context.healthcare
  Check these facts. For a full screen, run litmus init and fill in system.yaml.
```

The table follows, and the run ends with:

```text
Overall verdict: AMBER in preview
Requires legal review before deployment.
  Red: 0 · Amber: 1 · Clear: 9 (preview, not a pass)

Not legal advice. Not a notified body.
```

The exit code is `0`: an AMBER verdict does not meet the default `--fail-on red` threshold, in a preview or in a full screen.

The quick screen infers facts from keywords in the text and screens those. It answers none of the `influence` or `scope` questions, so it is never a complete screen. A system described in words the keyword list does not hold comes back `CLEAR in preview (not a pass)` with exit code `0`. The README's [Known limits](../README.md#known-limits) give the measured miss counts.

## Exit codes and CI

```bash
# Stop on a red verdict or an incomplete screen (the default)
litmus screen system.yaml --fail-on red

# Stop on amber as well
litmus screen system.yaml --fail-on amber
```

`--fail-on` takes `red`, `amber` or `none`, in any letter case. Anything else exits `2`. The five exit codes and what exit `0` does not mean are in [CI Integration](ci-integration.md#exit-codes).

## Next Steps

- [Article 5 Coverage](article-5-coverage.md): what each category means
- [Ruleset Authoring](ruleset-authoring.md): screen with a custom ruleset
- [CI Integration](ci-integration.md): GitHub Action setup, exit codes and SARIF
- [Release notes for 1.3.0](release-notes-v1.3.0.md): what changed and how to migrate

---

*Not legal advice. Not a notified body.*
