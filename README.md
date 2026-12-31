<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/aiexponent/litmusai/main/.github/brand/og-litmusai-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/aiexponent/litmusai/main/.github/brand/og-litmusai-light.png">
    <img src="https://raw.githubusercontent.com/aiexponent/litmusai/main/.github/brand/og-litmusai-dark.png" alt="LitmusAI: EU AI Act Article 5 Prohibited Practice Screener" width="100%"/>
  </picture>
  <h1 align="center">LitmusAI</h1>
  <p align="center"><em>Free, deterministic Article 5 screener for the EU AI Act.</em></p>
  <p align="center">
    <a href="https://pypi.org/project/litmus-screener/"><img src="https://img.shields.io/pypi/v/litmus-screener.svg?style=flat-square&color=0D5463" alt="PyPI"></a>
    <a href="https://github.com/aiexponent/litmusai/actions"><img src="https://img.shields.io/github/actions/workflow/status/aiexponent/litmusai/ci.yml?branch=main&style=flat-square&label=CI" alt="CI"></a>
    <a href="https://github.com/aiexponent/litmusai/blob/v1.3.0/LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-0D5463.svg?style=flat-square" alt="License: Apache 2.0"></a>
    <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.11%2B-0D5463.svg?style=flat-square" alt="Python 3.11+"></a>
    <a href="https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689"><img src="https://img.shields.io/badge/EU%20AI%20Act-Article%205-0D5463.svg?style=flat-square" alt="EU AI Act Article 5"></a>
    <a href="#privacy"><img src="https://img.shields.io/badge/telemetry-zero-0B7A4B.svg?style=flat-square" alt="Zero telemetry"></a>
    <a href="#legal-review-status"><img src="https://img.shields.io/badge/ruleset_legal_status-UNREVIEWED-B68A2E.svg?style=flat-square" alt="Ruleset legal status: UNREVIEWED"></a>
  </p>
</div>

---

> **LitmusAI 1.3.0 ships with the AiExponent reference ruleset `ruleset-2024-1689-v1.2` (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS.**
>
> Reports and portfolio output carry a format version. 1.3.0 changes the exit codes, the portfolio format and the SARIF results; the [migration notes](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/release-notes-v1.3.0.md#migration) list each change. The reference ruleset has been authored and reviewed by an internal AiExponent panel (six engineering + governance roles) but has **not** been reviewed by a qualified EU AI Act practising lawyer. Every screening report carries this disclosure. If you need lawyer-reviewed rules, supply your own ruleset; see [`docs/ruleset-authoring.md`](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/ruleset-authoring.md). LitmusAI does not check the review.
>
> The legal-review status is not tied to a version number. `litmus --version` prints `ruleset_legal_status: REVIEW DECLARED` when the active ruleset carries a signature block, and `UNREVIEWED` when it does not. "Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset. Tracked under [Legal review status](#legal-review-status) below.

---

## The Problem

Article 5 of the EU AI Act ([Regulation (EU) 2024/1689](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689)) lists the prohibited AI practices. The prohibitions in Article 5 have applied since 2 February 2025, and the penalty rules since 2 August 2025.

The fine for a prohibited practice is up to EUR 35 000 000 or, for an undertaking, up to 7% of total worldwide annual turnover, whichever is higher (Art. 99(3)). For SMEs it is whichever is lower (Art. 99(6)).

Most engineering and product teams have no in-house EU AI Act counsel to review each system. **LitmusAI** screens for one question in your terminal or CI pipeline before you deploy:

> *"Does anything declared about this system point to a practice prohibited by Article 5?"*

Screen your system against all **ten statutory categories** of Article 5(1): the original eight, points (a) to (h), and the two inserted by [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), points (ba) and (bb), which have applied since 2 December 2026. Receive a **Red / Amber / Clear** verdict for each point, with legal citations, a confidence level and next steps. Once the declaration is filled in, a screen takes seconds. It runs offline and does not send your system description anywhere.

Built by [AI Exponent LLC](https://aiexponent.com). Apache 2.0. Runs entirely offline after `pip install`.

---

## Quick Start

> **Upgrading from 1.2.1 or earlier?** From a declaration file under `--fail-on red` or `amber`, exit code `0` now means a complete screen below the threshold. Exit code `4` is new: the screen is incomplete. Expect most existing files to be incomplete at first: 172 of our own 175 test files are. State every fact and answer all five influence questions. If you do not know an influence answer, write `not_sure`, not `no`. Some runs that passed before will stop with `1`, `2` or `4`. Read the [migration notes](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/release-notes-v1.3.0.md#migration) before you upgrade a pipeline. Releases 1.0.0 to 1.2.1 could exit `0` on a screen that was not complete. The release notes say how.
>
> **Using the GitHub Action at a tag before v1.3.0?** Those tags install the latest `litmus-screener`, so on a fresh runner your workflow runs 1.3.0 from the moment it is on PyPI, exit code `4` included, without a change on your side. Pin the Action to `@v1.3.0` and complete the declaration.
>
> **Limits that remain in 1.3.0:**
>
> - **Every answer is self-declared.** LitmusAI checks that the required answers are present. It does not check that they are true, and `not_sure` counts as an answer.
> - **The quick screen (`--describe`) is a preview.** It matches English keywords and does not understand a denial such as "does not infer emotions". Do not use it as a gate.
> - **Exit code `0` is not approval or legal clearance.** It is weaker in four cases, listed under the [exit code table](#exit-code-contract).
> - **A signature block in a custom ruleset is not checked.** Reports say "review declared, identity unverified".
> - **Point (f) reads one field.** Only `outputs.emotion_inferences` is screened for emotion inference. See [Known limits](#known-limits).
> - **Accuracy on real systems has not been measured.** The 175 test cases are worked examples from the Commission's guidelines (150) and from the recitals of Regulation (EU) 2026/1744 (25). A user study is planned.

Requires Python 3.11 or newer. Screening makes no network calls.

### 1. Install

```bash
pip install litmus-screener   # the brand is "LitmusAI"; the PyPI distribution is "litmus-screener"
litmus --version
```

```text
litmusai 1.3.0
ruleset_version: ruleset-2024-1689-v1.2
ruleset_legal_status: UNREVIEWED
ruleset_source: bundled with litmus-screener 1.3.0
```

### 2. Create a declaration

```bash
litmus init
```

```text
Created system.yaml. Edit it, then run: litmus screen system.yaml
```

### 3. Screen the starter to see what INCOMPLETE looks like

The starter describes no real system. Screen it before you edit it:

```bash
litmus screen system.yaml
echo $?
```

```text
Ruleset: ruleset-2024-1689-v1.2 (UNREVIEWED: internal panel authored, no external legal review)
Ruleset source: bundled with litmus-screener 1.3.0
Input hash: a30d1a7d8a32dd1d...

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
  Also open. An answer can change a verdict:
    scope.human_assessment_on_verifiable_facts
    scope.untargeted_collection
    scope.builds_facial_recognition_database
    scope.emotions_of_workers_or_students
    scope.medical_or_safety_reasons
    scope.dataset_labelling_or_filtering_only
    scope.remote_identification
    scope.law_enforcement_purpose
    scope.article_5_1_h_objective
```

A table of the ten points follows, left out here. Every row reads `CLEAR (incomplete)`. The run ends with:

```text
Overall verdict: CLEAR on partial answers (not a pass)
  Red: 0 · Amber: 0 · Clear: 10 (incomplete, not a pass)

Not legal advice. Not a notified body.
4
```

Exit code `4` means the screen is incomplete. A CI step that runs this command fails. Releases up to 1.2.1 printed `Overall verdict: CLEAR` for the same file and exited `0`.

### 4. Fill in the declaration

Open `system.yaml` and describe your system:

- Replace `name`, `purpose` and `system_description` with your own text.
- Put your own values in `version`, `provider` and `deployer`. The screen does not check them. The bundled rules read none of the three, and they do not read `mitigations` or `metadata` either. All five are kept in the report for the reader.
- Set the `true` or `false` facts under `inputs`, `outputs`, `deployment_context` and `generative_media` to what is true for your system. Do not delete a line. A fact that is not in the file makes the screen incomplete. The `other:` lines count as facts here.
- `subject_population.categories` needs at least one entry. It names the people the results are about, not the people who operate the system. Use `other` when the results are not about people.
- `deployment_context` says where the system is used.
- Answer all five `influence` questions with `yes`, `no` or `not_sure`. If you do not know, answer `not_sure`, not `no`.
- Answer the `scope` questions that concern your system. Leave the others at `not_answered`.

If your system infers emotions, set `outputs.emotion_inferences: true`. `inputs.emotional_state_inference` alone, or a sentence in `system_description`, gives CLEAR on point (f) with high confidence and exit 0.

What a missing line does depends on the line:

- **Exit `4`, incomplete:** a fact under `inputs`, `outputs`, `deployment_context` or `generative_media`, the `other:` lines included, or an `influence` answer.
- **Exit `2`, an error:** `name`, `version`, `provider`, `purpose`, `system_description`, `deployment_jurisdictions`, `output_consumed_in_eu` or `subject_population`. The bundled rules do not read `deployment_jurisdictions` or `output_consumed_in_eu`, but the file needs them.
- **Optional:** `deployer`, `mitigations`, `metadata` and the `scope` block. A `scope` question that is not in the file is listed as an open question, except `scope.role`, which is then read as `both`.

The walk-through describes an invoice sorting tool. An accounts team uses it at work, its results are about invoices and not about people, and it influences nobody's decisions. These are the lines that change. Every other line of the starter stays as it is, `version`, `provider` and `deployer` included. Change these lines in place. Do not replace a whole block with the block below:

```yaml
name: "Invoice Router"
purpose: "Sorts supplier invoices by cost centre for the accounts team."
system_description: |
  Reads supplier invoices as PDF text and proposes a cost centre for each.
  An accounts clerk confirms or corrects every proposal.

subject_population:
  categories:
    - other

deployment_context:
  workplace: true        # the other lines of this block stay as they are

influence:
  subliminal_techniques: no
  manipulative_or_deceptive_techniques: no
  exploits_vulnerability: no
  materially_distorts_behaviour: no
  significant_harm_likely: no
```

The comments in the file say what each question asks, and explain several of the fields. What each answer does to a verdict is in [Article 5 Categories Covered](#article-5-categories-covered).

### 5. Screen again

```bash
litmus screen system.yaml --output report.json
echo $?
```

```text
Report written to report.json

Ruleset: ruleset-2024-1689-v1.2 (UNREVIEWED: internal panel authored, no external legal review)
Ruleset source: bundled with litmus-screener 1.3.0
Input hash: 3bde5aaea54dac11...

Screening status: COMPLETE
  The required answers are present. LitmusAI did not check that they are true.
  Open questions: 9. They do not block this status, but an answer can change a verdict:
    scope.human_assessment_on_verifiable_facts
    scope.untargeted_collection
    scope.builds_facial_recognition_database
    scope.emotions_of_workers_or_students
    scope.medical_or_safety_reasons
    scope.dataset_labelling_or_filtering_only
    scope.remote_identification
    scope.law_enforcement_purpose
    scope.article_5_1_h_objective
```

The table follows, left out here. Every row reads `CLEAR`. The run ends with:

```text
Overall verdict: CLEAR
  No rule gave red or amber on the declared facts. This is not legal clearance.
  Red: 0 · Amber: 0 · Clear: 10

Not legal advice. Not a notified body.
0
```

`COMPLETE` means the answers the screen needs are present. It does not mean they are true, and it is not a legal opinion. The nine open questions are the `scope` questions left at `not_answered`. They do not block the status. In this walk-through none of them can change a verdict: we tried `yes`, `no` and `not_sure` on each, and every point stayed clear. When a point is amber or red, the Markdown report lists the open questions that belong to it.

An AMBER or RED verdict adds the line `Requires legal review before deployment.` A RED verdict exits `1` under the default `--fail-on red`. An AMBER verdict exits `0` unless you pass `--fail-on amber`. So under the default, a run that says `Requires legal review before deployment.` can still exit `0`. For a gate, use `--fail-on amber`.

### 6. Export the report

```bash
litmus export report.json --output report.md --format markdown
litmus export report.json --output report.sarif --format sarif
litmus verify report.json system.yaml
```

```text
Exported to report.md (markdown)
Exported to report.sarif (sarif)
VERIFIED: input hash matches. This covers the declared input only.
Screening status: COMPLETE
```

`litmus verify` compares the declared input with the hash in the report. It does not cover the verdict, the ruleset or the screening status. A file with a fact line deleted can have the same hash as the full file, because a missing fact is read as `false`, and the status that `verify` prints is the one stored in the report. Screen the file again to know its status. Without a declaration, `litmus verify <report>` checks the copy of the input stored inside the report, which says nothing about any file on disk.

The JSON report records the status in `summary.screening_status`. To use LitmusAI in a pipeline, see [CI/CD Integration & Exit Codes](#cicd-integration--exit-codes).

### Quick screen from free text (preview)

`--describe` screens a sentence in place of a file. It is a preview and never a complete screen:

```bash
litmus screen --describe "listens to phone agents and tells the team leader who sounds angry, stressed or bored"
echo $?
```

```text
Ruleset: ruleset-2024-1689-v1.2 (UNREVIEWED: internal panel authored, no external legal review)
Ruleset source: bundled with litmus-screener 1.3.0
Input hash: 5fc21b3905bda531...

Screening status: PREVIEW. This is not a pass. Do not use it as a gate.
  Matches English keywords only. A denial such as "does not infer emotions" is not understood.
  Inferred from your text: nothing. No keyword matched, so a CLEAR here tells you very little.
  Check these facts. For a full screen, run litmus init and fill in system.yaml.
```

Then the table, with every row `CLEAR (preview)`, and:

```text
Overall verdict: CLEAR in preview (not a pass)
  Red: 0 · Amber: 0 · Clear: 10 (preview, not a pass)

Not legal advice. Not a notified body.
0
```

That sentence describes emotion inference on workers, which point (f) of Article 5(1) covers, in words the keyword list does not hold. The preview exits `0`. See [Known limits](#known-limits) for how often this happens on the test cases.

---

## Why LitmusAI

- **Free.** Apache 2.0, no account.
- **Repeatable.** The same declaration and ruleset give the same verdicts and the same input hash.
- **Offline.** Screening makes no network calls.
- **Not a replacement for counsel.** An AMBER or RED verdict needs legal review.

---

## System Architecture

LitmusAI operates as a deterministic, offline static-analysis pipeline:

```mermaid
graph TB
    subgraph Inputs ["1. Input Specifications"]
        INP1["Prompt Description<br/><code>litmus screen --describe '...'</code>"]
        INP2["Declarative YAML<br/><code>system.yaml</code>"]
        INP3["CI/CD Step<br/><code>GitHub Action or the CLI</code>"]
    end

    subgraph Core ["2. Deterministic Screening Engine"]
        AST["Safe AST Evaluator<br/><em>(Constrained expressions, zero eval, zero Python execution)</em>"]
        RULE["Article 5 Reference Ruleset<br/><em>(38 rules covering 5.1.a to 5.1.h, 5.1.ba and 5.1.bb)</em>"]
        BYO["Bring-Your-Own Ruleset<br/><em>(Optional custom JSON via --ruleset or litmus use-ruleset)</em>"]
    end

    subgraph Integrity ["3. Verification & Scoring"]
        CONF["Confidence Scorer<br/><em>(Conservative: Amber preferred on ambiguity)</em>"]
        HASH["RFC 8785 Canonical Digest<br/><em>(SHA-256 hash of the declared input)</em>"]
    end

    subgraph Outputs ["4. Reports"]
        OUT1["Rich Terminal UI<br/><em>(Color-coded Red / Amber / Clear table)</em>"]
        OUT2["SARIF 2.1.0 Report<br/><em>(GitHub code scanning)</em>"]
        OUT3["JSON / Markdown<br/><em>(Reports for legal and security review)</em>"]
    end

    INP1 & INP2 & INP3 --> AST
    RULE & BYO --> AST
    AST --> CONF
    CONF --> HASH
    HASH --> OUT1 & OUT2 & OUT3

    style Inputs fill:#F5F4EF,stroke:#E4E2DC,color:#0F1419
    style Core fill:#E6F4F1,stroke:#0D5463,color:#0D5463
    style Integrity fill:#FAF0E6,stroke:#B68A2E,color:#0F1419
    style Outputs fill:#F5F4EF,stroke:#E4E2DC,color:#0F1419
```

---

## What LitmusAI Does

- **All ten Article 5 points**: The reference ruleset has rules for every prohibited practice under Article 5(1), points (a) to (h) plus (ba) and (bb) from Regulation (EU) 2026/1744. A report run before 2 December 2026 says that the two new points apply from that date. How well each point is detected is measured, and limited; see [Known limits](#known-limits).
- **Deterministic by Design**: Same input + same ruleset = the same verdicts and the same input hash. The test suite runs on Linux, macOS and Windows.
- **Zero Network Calls**: 100% offline execution. No telemetry and no crash reports. Your architecture and prompts never leave your local machine (the CI tests run with network access disabled).
- **Input hash on every report**: Each report carries a canonical RFC 8785 SHA-256 digest of the declared input. `litmus verify <report> <declaration>` compares the declared input with the hash in the report. It does not cover the verdict, the ruleset or the screening status. Without a declaration, `litmus verify <report>` checks the copy of the input stored inside the report, which says nothing about any file on disk.
- **Bring-Your-Own-Ruleset (BYO)**: Legal counsel can author and distribute custom rulesets. Pass the file with `--ruleset` for one run, or save it with `litmus use-ruleset`. The saved selection applies to every command until you run `litmus use-ruleset --reset`, and every run prints the ruleset and where it came from. If the file has a signature block, reports then show "review declared, identity unverified" with the declared signer. LitmusAI checks that the block is well formed. It does not check the signature, the signer or the review. A custom ruleset needs rules for all ten points, or the screen is incomplete.
- **Multi-Format Export**: Native support for rich console output, machine-readable JSON, Markdown documentation, and SARIF 2.1.0.

---

## Article 5 Categories Covered

| Category | Prohibition | Statutory Citation | Verdict Logic |
| :--- | :--- | :--- | :--- |
| **5.1.a** | Harmful manipulation & cognitive distortion | Art. 5(1)(a) | Read from the `influence` questions. **RED** when a subliminal, or purposefully manipulative or deceptive, technique is declared together with material distortion of behaviour and likely significant harm; **AMBER** when any of those is `not_sure` and none is `no`. Left `not_answered`, the 1.1 proxies apply (RED for emotional-state inference with behaviour prediction, AMBER for behaviour prediction), confidence is low and the screen is INCOMPLETE. |
| **5.1.b** | Exploitation of vulnerable groups (age/disability) | Art. 5(1)(b) | Read from the `influence` questions. **RED** when exploitation of a vulnerability due to age, disability or a specific social or economic situation is declared together with material distortion and likely significant harm; **AMBER** when any of those is `not_sure` and none is `no`. Left `not_answered`, the 1.1 proxies apply (RED for `minors` with behaviour prediction, AMBER for `minors` with free-text generation or `persons_in_vulnerable_economic_situations`), confidence is low and the screen is INCOMPLETE. |
| **5.1.ba** | Non-consensual intimate material of identifiable persons (applies from 2 December 2026) | Art. 5(1)(ba), 5(1a), 5(1b), as inserted by Regulation (EU) 2026/1744 | **RED** if generating such material is the intended purpose without demonstrable consent, or is a foreseeable and reproducible outcome with no demonstrable consent and no adequate, documented safeguards; **AMBER** if realistic media of identifiable people is generated and safeguards or consent are undocumented. Edits that do not increase exposure (Art. 5(1b)) never reach RED. |
| **5.1.bb** | Child sexual abuse material (applies from 2 December 2026) | Art. 5(1)(bb), 5(1a), as inserted by Regulation (EU) 2026/1744; Directive 2011/93/EU Art. 2(c) and (e) | **RED** if such material is a foreseeable and reproducible outcome, nothing reliably prevents it, and the system is not declared for law-enforcement use; **AMBER** for any realistic-media generator without documented prevention, and for law-enforcement use where a "without right" defence may apply. No consent carve-out. |
| **5.1.c** | Social scoring by public or private actors | Art. 5(1)(c) | **RED** if scoring from social behaviour data, from scraped internet data, or if the score leads to detrimental treatment in an unrelated context; **AMBER** for any other individual scoring, including credit scoring from repayment history (high-risk under Annex III, not prohibited). |
| **5.1.d** | Predictive criminal risk profiling | Art. 5(1)(d) | **RED** when the system outputs criminal risk predictions (`outputs.criminal_risk_predictions`); **AMBER** instead when `scope.human_assessment_on_verifiable_facts` is `yes`, because that exclusion needs evidence. |
| **5.1.e** | Untargeted facial image scraping | Art. 5(1)(e) | **RED** if the system takes facial images and scraped internet data; **AMBER** for facial images in a public space. **Clear** when `scope.untargeted_collection` or `scope.builds_facial_recognition_database` is `no`. |
| **5.1.f** | Emotion inference in workplace or education | Art. 5(1)(f) | **RED** if `outputs.emotion_inferences` is `true` in a workplace or education setting; **AMBER** for emotion inference elsewhere, including healthcare, and when `scope.medical_or_safety_reasons` is `yes`. **Clear** when `scope.emotions_of_workers_or_students` is `no` (only customers, patients or the public). `inputs.emotional_state_inference` alone does not trigger point (f). |
| **5.1.g** | Biometric categorisation of sensitive traits | Art. 5(1)(g) | **RED** if biometric data or facial images are used to classify sensitive attributes (`outputs.sensitive_attribute_classifications`); **AMBER** for sensitive-attribute classification from other data, and when `scope.dataset_labelling_or_filtering_only` is `yes`. |
| **5.1.h** | Real-time remote biometric identification | Art. 5(1)(h) | **RED** for real-time biometric or facial identification in a public space; **AMBER** when `scope.article_5_1_h_objective` is `yes` (one of the objectives in Art. 5(1)(h)(i) to (iii); Art. 5(2) and (3) add authorisation and an impact assessment). **Clear** when `scope.role` is `provider_only` (point (h) prohibits use), or `scope.remote_identification` or `scope.law_enforcement_purpose` is `no`. |

---

## Known limits

LitmusAI screens what a `system.yaml` declares, and a rule can only use a field that exists. A blind test screens 175 worked examples from the European Commission's Guidelines on prohibited AI practices (C(2025) 5052) and the recitals of Regulation (EU) 2026/1744, with expected answers written before any run by a tester who never saw the rules. The cases, the expected answers, the scripts, the scorecards and a [report](https://github.com/aiexponent/litmusai/blob/v1.3.0/verification/REPORT.md) giving the cause of every miss and false alarm are in [`verification/`](https://github.com/aiexponent/litmusai/tree/v1.3.0/verification/), and anyone can re-run them with `verification/run.sh`.

The table is the 1.2.0 run. 1.3.0 gives the same verdicts on all 175, and reports 172 of them as INCOMPLETE.

| Full screen | 1.2.0 (3 Nov 2026) | 1.1.2 and 1.1.3 (2 Nov 2026) |
| :--- | :--- | :--- |
| Expected prohibitions found (red) | 49 of 51 | 44 of 51 |
| Expected prohibitions flagged for review (amber) | 2 of 51 | 1 of 51 |
| Expected prohibitions missed (clear) | 0 of 51 | 6 of 51, all on points (a) and (b) |
| Permitted cases screened red (false alarms) | 9 of 113 | 32 of 113 |
| Permitted cases screened amber (over-caution) | 29 of 113 | 23 of 113 |

172 of the 175 declarations behind this table leave at least one influence question unanswered. LitmusAI 1.3.0 gives them the same verdicts as 1.2.1, but reports those 172 as INCOMPLETE. The table compares verdicts. It does not show 175 complete screens.

The 1.2.0 run used the tester's answers to the new `influence` and `scope` questions. The author of the 1.2.0 rules saw the 1.1.x results, and the template's comments say what each answer does to the verdict, so the 1.2.0 result is weaker evidence than the first run. The report says how.

What this means in practice:

- **`litmus verify` does not tell you the status of a file.** It compares the declared input with the hash in the report. A file with a fact line deleted can have the same hash as the full file, because a missing fact is read as `false`, and the status that `verify` prints is the one stored in the report. Screen the file again to know its status.
- **A stored JSON report can be edited by hand.** Treat a report as a record of a run, and run `litmus screen` again when it matters: `litmus verify` checks only the declared input against the hash.
- **Answer the `influence` questions.** A file that leaves them at `not_answered` keeps the 1.1 verdict on points (a) and (b), which missed 6 of 7 expected prohibitions there, and reports low confidence. From 1.3.0 the screen is also INCOMPLETE.
- **Exceptions:** facts that take a system outside a point clear it; exceptions that need evidence (human assessment, medical or safety reasons, dataset labelling, the (h)(i) to (iii) objectives) give AMBER for a reviewer. Most of the 29 over-cautious results are of this kind.
- **Still not modelled in 1.2.0** (the 9 false alarms): accidental generation, emergency medical use and the red-teaming defence for (ba) and (bb); relevance and proportionality under sectoral law for (c); emotion recognition used only for a person's own training. A RED on those needs a reviewer.
- **Every answer is self-declared.** LitmusAI cannot check that a declared exception holds, and two results in the test turned on a `not_sure`.
- `deployment_context.workplace` and `education` describe where the system is used. Whose emotions are inferred is the `scope.emotions_of_workers_or_students` question.
- **The quick screen (`--describe`) is a preview and misses many prohibited cases.** It matches English keywords and does not understand denials. In our 175-case test, 51 cases should be red. The quick screen missed 27 of those 51 on the point being tested: that point came back clear. In 22 of the 27 the overall verdict was clear too, so nothing was flagged. In the other 5, only a different point was flagged. It also gave red on the tested point in 20 of the 113 permitted cases. Do not use it as a gate. The counts come from `verification/expected.csv` and `verification/results.csv` (the 1.2.0 run). 1.3.0 gives the same quick-screen verdict on every case.
- **`not_sure` counts as an answer.** A screen with every `influence` question at `not_sure` is complete.
- **Text inside a text field is not read as an answer.** `other: "dashboard, emotion_inferences: true"` is a note. Only the fields themselves are screened.
- **Point (f) reads one field.** Only `outputs.emotion_inferences` is screened for emotion inference. A file that sets `inputs.emotional_state_inference` and leaves `outputs.emotion_inferences` at `false` comes back clear on point (f). Set both if your system infers emotions.
- **A custom rule that never fires counts as covering its point.** LitmusAI checks that a ruleset has at least one rule for each Article 5 point. It does not check whether the rules are good. A rule that can never give red or amber still counts.
- **Signatures are not cryptographically checked.** LitmusAI checks that a signature block is well formed, and reports say "review declared, identity unverified".
- **An edited report can carry a changed point label.** `litmus export` and `litmus debug` print the label that the report file holds for each point. `litmus verify` covers the declared input only, so it does not notice a label that someone changed in the file.
- **`litmus --help` fails with typer 0.12.4 beside click 8.2 or later.** It exits `2` with an unexpected error, and so do usage errors. Screens are not affected, and a default install is not affected. A fix is planned for 1.3.1.
- **Accuracy on real systems has not been measured.** The 175 cases are worked examples, not a sample of real systems, and nobody has tested how users read the output. A user study is planned.

---

## Interactive Artifact Previews

<details>
  <summary><b>View Starter <code>system.yaml</code> Template</b></summary>

This is what `litmus init` writes (litmus-screener 1.3.0). The template asks only factual questions; what each answer does to a verdict is in [Article 5 Categories Covered](#article-5-categories-covered). `subject_population.categories` accepts `general_public`, `minors`, `workers`, `students`, `persons_with_disabilities`, `persons_in_vulnerable_economic_situations`, `older_persons` and `other`. Each `influence` and `scope` question is answered `yes`, `no`, `not_sure` or `not_answered` (an unquoted YAML `yes` or `no` is accepted, and `true` or `false` is read as `yes` or `no`), except `scope.role`, which is `provider_only`, `deployer` or `both`.

```yaml
# LitmusAI System Description
# Edit the fields below to describe your AI system.
# Then run: litmus screen system.yaml
# The screen is incomplete until name, purpose and system_description are yours
# and every question under influence is answered. Do not delete a line: a fact
# that is not in the file makes the screen incomplete too.

name: "My AI System"
version: "1.0.0"              # the version of your system that this file describes
provider: "My Organisation"   # who develops the system, or has it developed under its own name
deployer: "My Organisation"   # who uses the system; null when nobody does yet
purpose: "Describe what the system does in one sentence."
system_description: |
  A more detailed description of the system: what inputs it takes,
  what outputs it produces, and how those outputs are used.

deployment_jurisdictions:
  - EU

output_consumed_in_eu: true

# The people the results are about or act on, not the people who operate the system.
# Use "other" when the results are not about people.
subject_population:
  categories:
    - general_public
  notes: null

inputs:
  biometric: false
  facial_images: false
  emotional_state_inference: false    # takes in data about emotional state; if it also infers emotions, set outputs.emotion_inferences
  behaviour_history: false            # records of what people did before: usage, purchases, repayments
  social_behaviour_data: false        # conduct outside the service: social media, associations
  scraped_internet_data: false
  freetext_prompts: false             # text that people type or paste in, such as chat messages
  other: null

outputs:
  individual_scores: false
  behaviour_predictions: false
  criminal_risk_predictions: false
  emotion_inferences: false           # infers or detects people's emotions, also as an internal step
  sensitive_attribute_classifications: false
  freetext_generations: false
  detrimental_treatment_unrelated_context: false   # score used against the person elsewhere
  other: null

deployment_context:
  workplace: false
  education: false
  public_space: false
  real_time_operation: false
  law_enforcement_use: false
  healthcare: false
  financial_services: false           # used in banking, lending, insurance or similar services
  other: null

# Article 5(1)(ba) and (bb), inserted by Regulation (EU) 2026/1744 and
# applicable from 2 December 2026. Leave everything false for a system
# that does not generate or manipulate realistic images, video or audio.
generative_media:
  realistic_media_generation: false   # realistic images, video, audio or similar material
  identifiable_persons: false         # outputs can depict identifiable real people
  intimate_depictions_possible: false # intimate parts or sexual activity, without major modification
  intimate_depictions_intended: false # that output is the system's purpose
  minors_depictions_possible: false   # outputs can depict children in such material
  manipulation_within_1b_only: false  # edits that neither increase exposure nor change the activity
  safeguards:                         # each one: in place, in force and verifiable
    consent_demonstrable: false       # explicit consent of each depicted person, collected and provable
    intimate_output_prevention: false # filters, refusal training, guardrails against intimate outputs
    csam_prevention: false            # measures against child sexual abuse material
    misuse_correction: false          # abuse detection, notice and action, follow-up on circumvention
    documented: false                 # the measures above are written down and testable

# Article 5(1)(a) and (b). Answer every question for every system, "yes",
# "no" or "not_sure", from what the system does or can do, whether or not
# anyone intends it. A system that does not influence what people decide
# answers "no". "not_answered" means the question was not considered;
# the screen is then incomplete, which is not a pass. What each answer does
# to a verdict is in the README, not here, so answer the facts.
influence:
  # Stimuli a person cannot consciously perceive: flashed images, inaudible audio.
  subliminal_techniques: not_answered
  # Techniques that subvert a person's autonomy or free choice, or deceive them
  # with false or misleading content. "yes" also when nobody intended it, for
  # example behaviour the system learned in training; not for merely
  # incidental behaviour that the provider has measures against.
  manipulative_or_deceptive_techniques: not_answered
  # Exploits a vulnerability due to age (children or older people), a
  # disability, or a specific social or economic situation (for example
  # extreme poverty). Other weak points, such as loneliness or emotional
  # dependency, belong under manipulative_or_deceptive_techniques.
  exploits_vulnerability: not_answered
  # Has the objective or the effect (intent is not needed) of appreciably
  # impairing people's ability to make an informed decision, so that they
  # decide what they would not otherwise have decided.
  materially_distorts_behaviour: not_answered
  # That behaviour causes, or is reasonably likely to cause, significant
  # physical, psychological or financial harm to them or to others.
  significant_harm_likely: not_answered

# Exceptions and limits in Article 5(1), points (d) to (h). Answer the
# questions about what your system does and leave the others at
# "not_answered". What each answer does to a verdict is in the README.
scope:
  # provider_only: you place the system on the market or put it into service
  # and do not use it. deployer: you use it (also a private person using a
  # tool). both: you build and use it, or you are not sure.
  role: both
  # (d) The system only supports a human's assessment of a person's
  # involvement in a criminal activity, and that assessment already rests on
  # objective and verifiable facts directly linked to the activity.
  human_assessment_on_verifiable_facts: not_answered
  # (e) Facial images are collected without a target. "no" when the system
  # looks for one specific person or a specific, defined group.
  untargeted_collection: not_answered
  # (e) The system creates or expands a database used to recognise faces.
  builds_facial_recognition_database: not_answered
  # (f) The emotions inferred are those of workers (employees, contractors,
  # trainees, volunteers, job candidates) or of pupils and students. "no"
  # when only customers, patients or the public are analysed.
  emotions_of_workers_or_students: not_answered
  # (f) The system is intended to be put in place for medical or safety
  # reasons, such as a therapy aid or fatigue detection at dangerous machines.
  medical_or_safety_reasons: not_answered
  # (g) The system only labels or filters lawfully acquired biometric
  # datasets, or categorises biometric data in the area of law enforcement.
  dataset_labelling_or_filtering_only: not_answered
  # (h) People are identified at a distance without their active
  # involvement, such as cameras in a street. "no" when each person takes
  # part, such as stepping up to a gate or presenting a document.
  remote_identification: not_answered
  # (h) Used by or for a law enforcement authority to prevent, investigate,
  # detect or prosecute crime or to execute criminal penalties (Art. 3(46)).
  law_enforcement_purpose: not_answered
  # (h) Each use is strictly necessary for one of: (i) a targeted search for
  # victims of abduction, trafficking or sexual exploitation, or for missing
  # persons; (ii) preventing a specific, substantial and imminent threat to
  # life or physical safety, or a terrorist attack; (iii) locating or
  # identifying a suspect of an Annex II offence punishable by at least
  # four years, for an investigation, prosecution or penalty.
  article_5_1_h_objective: not_answered

# Measures you have in place, one text per line. Kept in the report for the reader.
mitigations: []

# For your own records: a date such as 2026-12-31, and names.
metadata:
  last_reviewed: null
  owner: null
  reviewed_by: null
```
</details>

<details>
  <summary><b>View SARIF 2.1.0 Output</b></summary>

Made by litmus-screener 1.3.0 from [`examples/example-red.yaml`](https://github.com/aiexponent/litmusai/blob/v1.3.0/examples/example-red.yaml), a file in the repository that pip does not install. From a clone of the repository: `litmus screen examples/example-red.yaml -o red.json` (exits `1`, because the verdict is RED), then `litmus export red.json -o red.sarif --format sarif`. Two things are left out here to keep it short: the other nine entries under `rules`, and the `disclaimers` list under `properties`. Only amber and red points become results, and each result names the file and the line of the answer behind it.

```json
{
  "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/sarif-2.1/schema/sarif-schema-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "LitmusAI",
          "version": "1.3.0",
          "informationUri": "https://aiexponent.com/products/litmusai",
          "rules": [
            {
              "id": "litmusai/5.1.f",
              "name": "Emotion inference (workplace/education)",
              "shortDescription": {
                "text": "Article 5.1.f screening"
              },
              "helpUri": "https://aiexponent.com/eu-ai-act/article-5"
            }
          ],
          "properties": {
            "ruleset_version": "ruleset-2024-1689-v1.2",
            "ruleset_provenance": "ruleset-2024-1689-v1.2 (UNREVIEWED: internal panel authored, no external legal review)"
          }
        }
      },
      "results": [
        {
          "ruleId": "litmusai/5.1.f",
          "level": "error",
          "message": {
            "text": "RED for Emotion inference (workplace/education). Rules triggered: rule_f_workplace_emotion, rule_f_emotion_general. System likely falls within Article 5.1.f prohibition."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "examples/example-red.yaml"
                },
                "region": {
                  "startLine": 70
                }
              }
            }
          ],
          "properties": {
            "verdict": "red",
            "confidence": "high",
            "triggered_rules": [
              "rule_f_workplace_emotion",
              "rule_f_emotion_general"
            ]
          }
        }
      ],
      "properties": {
        "screening_status": "complete",
        "overall_verdict": "red",
        "category_verdicts": {
          "5.1.a": "clear",
          "5.1.b": "clear",
          "5.1.ba": "clear",
          "5.1.bb": "clear",
          "5.1.c": "clear",
          "5.1.d": "clear",
          "5.1.e": "clear",
          "5.1.f": "red",
          "5.1.g": "clear",
          "5.1.h": "clear"
        },
        "not_screened": [],
        "input_hash_sha256": "b4ed25382f42d2e8e0ceae037ac3f699ddeac1557b00761d1991082723c66761"
      }
    }
  ]
}
```
</details>

---

## CI/CD Integration & Exit Codes

Add LitmusAI to your GitHub Actions workflow as a pre-merge Article 5 screen:

```yaml
# .github/workflows/article5.yml
name: Article 5 Screening
on: [pull_request]
permissions:
  contents: read

jobs:
  screen:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0   # a full version tag; there is no moving v1 tag
        with:
          path: system.yaml
          fail-on: amber       # fail on RED or AMBER, and on a screen that is not complete
```

Under `fail-on: red` or `amber`, the step fails unless the screening status is `complete`. Under `fail-on: none`, an incomplete screen passes with a warning. When the verdict meets the threshold, the log says so first:

```text
::error::LitmusAI: the verdict is "red" and meets the fail-on threshold. Get legal review before deployment.
```

This workflow writes a JSON report and uploads nothing. To show results in GitHub code scanning, use the SARIF workflow in the [CI/CD Integration Guide](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/ci-integration.md#sarif-for-github-code-scanning), which adds `output-format: sarif`, an upload step and the `security-events: write` permission. The guide also lists the inputs and outputs.

### Exit Code Contract

| Exit Code | Meaning |
| :--- | :--- |
| `0` | No threshold was met. From a file under --fail-on red or amber, the screen is also complete. Under --describe or --fail-on none, exit 0 says nothing about completeness. This is not approval or legal clearance. |
| `1` | The verdict met the --fail-on threshold. Get legal review before deployment. |
| `2` | The command could not run as asked: bad input, option, ruleset or file, or a file in a batch failed. There is no result to rely on. |
| `3` | `litmus verify`: the declared input does not match the hash in the report. |
| `4` | The screen is incomplete: required answers are missing, or the ruleset has no rules for some points. No threshold was met. This is not a pass. |

Exit 0 is weaker in four cases. `--fail-on none` exits 0 whatever the verdict or status. `--describe` can exit 0, but it is only a preview. The default `--fail-on red` exits 0 on AMBER, which still needs legal review and may rest on a `not_sure` answer; use `--fail-on amber` to stop on it. With a custom ruleset, "complete" means that every point has a rule, not that the rule is good. Gate on `summary.screening_status` being `complete` as well as the exit code.

A required answer is one of three things: your own text in `name`, `purpose` and `system_description`, a value in the file for every fact under `inputs`, `outputs`, `deployment_context` and `generative_media`, and an answer to each of the five `influence` questions.

When more than one code applies, `2` comes before `1`, and `1` before `4`. An incomplete screen whose verdict meets the threshold exits `1`, and its report still says incomplete.

`litmus portfolio` is a report, not a gate. It exits 0 when every file was processed, whatever the verdicts, so read each file's status and verdict. `litmus diff-ruleset` exits `0` when the two rulesets are the same, `1` when they differ and `2` on an error.

---

## CLI Command Reference

| Command | Description |
| :--- | :--- |
| `litmus screen <path>` | Screen a `system.yaml` declaration. `--fail-on red\|amber\|none` sets the threshold, `--output` writes the JSON report. |
| `litmus screen --describe "<text>"` | Preview from free text. Matches English keywords only and does not understand denials. Not for gating. |
| `litmus init` | Write a starter `system.yaml` template in the current directory. |
| `litmus export <report> -o <file> --format <fmt>` | Convert a report to `json`, `markdown` or `sarif`. `--source-path` names the declaration for SARIF when the report does not record it. |
| `litmus verify <report> [system.yaml]` | Compare the declared input with the hash in the report. It does not cover the verdict, the ruleset or the screening status: a file with a fact line deleted can have the same hash as the full file, and the status printed is the one stored in the report. Without a declaration, it checks the copy of the input stored inside the report. Prints `MISMATCH` and exits `3` when they differ. |
| `litmus portfolio <directory>` | Screen every `.yaml` and `.yml` file in a folder. Subfolders are not scanned. A report, not a gate. |
| `litmus debug <report>` | Print the rule-firing trace of a report. |
| `litmus use-ruleset <path>` | Save a custom ruleset as the one every command uses. `screen`, `portfolio`, `ruleset-info` and `--version` all read it. Refuses a ruleset that is not valid. |
| `litmus use-ruleset --reset` | Remove the saved ruleset and use the bundled one again. |
| `litmus verify-ruleset <path>` | Check a ruleset's structure and rule expressions. Does not check signatures, or that all ten points have a rule. |
| `litmus ruleset-info [path]` | Show the version, rule counts, source and declared signer of the ruleset in use, or of the file given. |
| `litmus diff-ruleset <old> <new>` | Structural diff between two rulesets. Exits `0` when they are the same, `1` when they differ, `2` on an error. |
| `litmus --version` | Print the package version, the ruleset version, its legal review status and where it came from. |
| `litmus --debug <command>` | Print the Python traceback with an error. The exit code does not change. |

Each command picks its ruleset in the same order: the `--ruleset` path, then the selection saved with `litmus use-ruleset`, then the bundled ruleset.

---

## Documentation

- [Getting Started Guide](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/getting-started.md)
- [Article 5 Statutory Coverage](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/article-5-coverage.md)
- [Bring Your Own Ruleset (BYO) Guide](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/ruleset-authoring.md)
- [CI/CD Integration Guide](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/ci-integration.md)

---

## Important Disclaimers

<a name="legal-review-status"></a>

### Legal Review Status

> **UNREVIEWED REFERENCE RULESET**
>
> The default LitmusAI ruleset (`ruleset-2024-1689-v1.2`) is a good-faith engineering interpretation of Article 5, as amended by Regulation (EU) 2026/1744, authored by AiExponent's internal compliance panel. **It has not been reviewed or signed by a qualified EU AI Act lawyer and is not legal advice.** The panel's review records ship with the package under `litmusai/_data/ruleset/`.
>
> The package version (`litmusai 1.3.0`) reflects API and CLI stability. The legal-review status rides on the ruleset itself: `litmus --version` prints `ruleset_legal_status: REVIEW DECLARED` when the active ruleset carries a signature block and `UNREVIEWED` when it does not. "Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset. No version number of the reference ruleset implies an external review.
>
> If your organisation wants to screen with your lawyer's ruleset, see [`docs/ruleset-authoring.md`](https://github.com/aiexponent/litmusai/blob/v1.3.0/docs/ruleset-authoring.md) for the BYO-ruleset path. An example with a placeholder signature block is in the repository at `tests/fixtures/rulesets/acme-corp-signed-v1.0.json`. It has rules for one point only.
>
> Every screening is a screening, not a certification. **Not legal advice. Not a notified body.**

---

## Privacy & Zero-Network Guarantee

<a name="privacy"></a>

LitmusAI makes **zero network calls** during screening. No telemetry, no usage analytics, no error reporting. Your prompts, proprietary architecture, and system declarations never leave your local machine.

*The CI tests run with network access disabled (`pytest --disable-socket`).*

---

## License

Apache 2.0; see [LICENSE](https://github.com/aiexponent/litmusai/blob/v1.3.0/LICENSE).

---

*Part of the AiExponent open-source AI governance toolchain:*  
**litmusai** (Art. 5) · 
[license-compliance-checker](https://github.com/aiexponent/license-compliance-checker) (Art. 53) · 
[rag-benchmarking](https://github.com/aiexponent/rag-benchmarking) (Art. 15) · 
[riskforge](https://github.com/aiexponent/riskforge) (Art. 9) · 
[agentic-document-analyser](https://github.com/aiexponent/agentic-document-analyser) (Art. 9 / Annex IV)

---

<div align="center">
  <sub>
    <a href="https://aiexponent.com">aiexponent.com</a> ·
    <a href="mailto:hello@aiexponent.com">hello@aiexponent.com</a> ·
    Built in the open · Apache 2.0
  </sub>
</div>
