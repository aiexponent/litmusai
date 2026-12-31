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
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-0D5463.svg?style=flat-square" alt="License: Apache 2.0"></a>
    <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.11%2B-0D5463.svg?style=flat-square" alt="Python 3.11+"></a>
    <a href="https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689"><img src="https://img.shields.io/badge/EU%20AI%20Act-Article%205-0D5463.svg?style=flat-square" alt="EU AI Act Article 5"></a>
    <a href="#privacy"><img src="https://img.shields.io/badge/telemetry-zero-0B7A4B.svg?style=flat-square" alt="Zero telemetry"></a>
    <a href="#legal-review-status"><img src="https://img.shields.io/badge/ruleset_legal_status-UNREVIEWED-B68A2E.svg?style=flat-square" alt="Ruleset legal status: UNREVIEWED"></a>
  </p>
</div>

---

> **LitmusAI 1.2.1 ships with the AiExponent reference ruleset `ruleset-2024-1689-v1.2` (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS.**
>
> The package's CLI surface, JSON/SARIF schema, and BYO-ruleset contract are stable for production integration. The reference ruleset has been authored and reviewed by an internal AiExponent panel (six engineering + governance roles) but has **not** been reviewed by a qualified EU AI Act practising lawyer. Every screening report carries this disclosure prominently. If you need lawyer-reviewed rules, supply your own ruleset; see [`docs/ruleset-authoring.md`](docs/ruleset-authoring.md). LitmusAI does not check the review.
>
> The legal-review status is not tied to a version number. `litmus --version` prints `ruleset_legal_status: REVIEW DECLARED` when the active ruleset carries a signature block, and `UNREVIEWED` when it does not. "Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset. Tracked under [Legal review status](#legal-review-status) below.

---

## The Problem

On **February 2, 2025**, Article 5 of the EU AI Act ([Regulation (EU) 2024/1689](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689)) entered into active legal enforcement across all 27 EU member states. 

Placing a prohibited AI practice on the market or putting it into service is **strictly illegal** and carries statutory administrative fines of up to **€35,000,000 or 7% of total worldwide annual turnover**.

Most engineering and product teams do not have an in-house EU AI Act counsel to review every model prompt, feature iteration, or system deployment. **LitmusAI** answers one critical question in your terminal or CI pipeline before you deploy:

> *"Is this AI practice prohibited under Article 5?"*

Screen your system against all **ten statutory categories** of Article 5(1): the original eight, points (a) to (h), and the two inserted by [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), points (ba) and (bb), which apply from 2 December 2026. Receive a per-category **Red / Amber / Clear** verdict with exact legal citations, confidence levels, and concrete remediation advice, in under 60 seconds, completely offline, and without uploading sensitive system descriptions to any third-party server.

Built by [AI Exponent LLC](https://aiexponent.com). Apache 2.0. Runs entirely offline after `pip install`.

---

## Quick Start

> **If you use 1.2.1 or earlier to gate a deployment, read this first.** An independent review of the published 1.2.1 package found ways a screen can exit `0` when it should not. We plan to fix the unanswered-question, ruleset and `--fail-on` problems below in 1.3.0. The quick screen will still match keywords; the plan is to label it a preview. Until then:
>
> - **Screen a YAML declaration, not free text.** The quick screen (`--describe`) matches English keywords and misses systems described in different words.
> - **Do not pass a file and `--describe` together.** The file is ignored.
> - **Answer the questions before you rely on a result.** Fill in all the `influence` questions, for points (a) and (b), and every `scope` question that applies to your system. If you screen the `litmus init` starter without filling it in, the run exits `0`.
> - **Pass a custom ruleset with `--ruleset` on every run.** `litmus use-ruleset` does not change what `litmus screen` uses. Only `litmus --version` reads the saved selection.
> - **Test a custom ruleset on a system you know is prohibited.** A rule with a broken expression is skipped without an error, and `litmus verify-ruleset` does not catch it.
> - **Check the spelling of `--fail-on`.** An unknown value such as `redd`, or uppercase `RED`, raises no error, and the run exits `0` even on a RED verdict.
> - **Do not treat exit code `0` as an approval or a legal clearance.**
>
> Affected versions: every release from 1.0.0 to 1.2.1. We reproduced the problems on the published packages. The `influence` and `scope` questions exist only in 1.2.0 and 1.2.1.

```bash
pip install litmus-screener   # the brand is "LitmusAI"; the PyPI distribution is "litmus-screener"
```

```bash
# 1. Quick screen from a plain-text prompt
litmus screen --describe "a chatbot for mental health support for teenagers"

# 2. Or initialize a structured declaration for your system
litmus init                                         # creates system.yaml starter template
litmus screen system.yaml --output report.json      # full ten-category evaluation

# 3. Export audit-ready reports for legal or security teams
litmus export report.json -o report.sarif --format sarif
```

<p align="center">
  <img src="https://raw.githubusercontent.com/aiexponent/litmusai/main/.github/assets/terminals/litmus-terminal.svg" alt="LitmusAI CLI Terminal Execution Preview: Article 5 Prohibited Practice Screening" width="100%"/>
</p>

---

## Why LitmusAI

| Evaluation Method | Cost | Turnaround | Deterministic / Repeatable? | Offline / Zero-Telemetry? |
| :--- | :--- | :--- | :--- | :--- |
| **Big 4 Consulting** | €50K–€150K | 4–8 Weeks | ❌ No (Advisory opinion) | ❌ No (NDAs & data sharing) |
| **Enterprise GRC Platforms** | $40K–$120K/yr | Weeks | ⚠️ Partial | ❌ No (Transfers system specs to cloud) |
| **Internal Spreadsheets** | "Free" | Days | ❌ No (Human error) | ⚠️ Manual |
| **LitmusAI** | **Free (Apache 2.0)** | **< 60 seconds** | **✅ Yes (Deterministic hash)** | **✅ Yes (100% offline, zero network)** |

---

## System Architecture

LitmusAI operates as a deterministic, offline static-analysis pipeline:

```mermaid
graph TB
    subgraph Inputs ["1. Input Specifications"]
        INP1["Prompt Description<br/><code>litmus screen --describe '...'</code>"]
        INP2["Declarative YAML<br/><code>system.yaml</code>"]
        INP3["CI/CD Gate<br/><code>GitHub Actions / Pre-commit</code>"]
    end

    subgraph Core ["2. Deterministic Screening Engine"]
        AST["Safe AST Evaluator<br/><em>(Constrained expressions, zero eval, zero Python execution)</em>"]
        RULE["Article 5 Reference Ruleset<br/><em>(38 rules covering 5.1.a to 5.1.h, 5.1.ba and 5.1.bb)</em>"]
        BYO["Bring-Your-Own Ruleset<br/><em>(Optional lawyer-signed JSON via --ruleset)</em>"]
    end

    subgraph Integrity ["3. Verification & Scoring"]
        CONF["Confidence Scorer<br/><em>(Conservative: Amber preferred on ambiguity)</em>"]
        HASH["RFC 8785 Canonical Digest<br/><em>(SHA-256 tamper-evident input hash)</em>"]
    end

    subgraph Outputs ["4. Audit-Ready Artifacts"]
        OUT1["Rich Terminal UI<br/><em>(Color-coded Red / Amber / Clear table)</em>"]
        OUT2["SARIF 2.1.0 Report<br/><em>(GitHub Security tab & GitLab SAST)</em>"]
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
- **Deterministic by Design**: Same input + same ruleset = identical output, guaranteed across platforms.
- **Zero Network Calls (NFR-8)**: 100% offline execution. No telemetry, no telemetry pings, no crash reports. Your architecture and prompts never leave your local machine (enforced in CI via `pytest-socket`).
- **Cryptographic Tamper-Evidence**: Generates a canonical RFC 8785 SHA-256 digest on every report. Verify report integrity anytime via `litmus verify <report>`.
- **Bring-Your-Own-Ruleset (BYO)**: Legal counsel can author and distribute custom rulesets. Pass the file with `--ruleset` on each `litmus screen` run. In 1.2.1, `litmus use-ruleset` does not change what `screen` uses: without `--ruleset`, `screen` runs the bundled ruleset. If the file has a signature block, the report's provenance line reads `(SIGNED by: <signer> · <date> · signature verified)` in place of `UNREVIEWED`. LitmusAI checks only that the block is well formed. It does not check the signature, the signer or the review, so do not read that line as proof of a legal review.
- **Multi-Format Export**: Native support for rich console output, machine-readable JSON, Markdown documentation, and SARIF 2.1.0.

---

## Article 5 Categories Covered

| Category | Prohibition | Statutory Citation | Verdict Logic |
| :--- | :--- | :--- | :--- |
| **5.1.a** | Harmful manipulation & cognitive distortion | Art. 5(1)(a) | Read from the `influence` questions. **RED** when a subliminal, or purposefully manipulative or deceptive, technique is declared together with material distortion of behaviour and likely significant harm; **AMBER** when any of those is `not_sure` and none is `no`. Left `not_answered`, the 1.1 proxies apply (RED for emotional-state inference with behaviour prediction, AMBER for behaviour prediction) and confidence is low. |
| **5.1.b** | Exploitation of vulnerable groups (age/disability) | Art. 5(1)(b) | Read from the `influence` questions. **RED** when exploitation of a vulnerability due to age, disability or a specific social or economic situation is declared together with material distortion and likely significant harm; **AMBER** when any of those is `not_sure` and none is `no`. Left `not_answered`, the 1.1 proxies apply (RED for `minors` with behaviour prediction, AMBER for `minors` with free-text generation or `persons_in_vulnerable_economic_situations`) and confidence is low. |
| **5.1.ba** | Non-consensual intimate material of identifiable persons (applies from 2 December 2026) | Art. 5(1)(ba), 5(1a), 5(1b), as inserted by Regulation (EU) 2026/1744 | **RED** if generating such material is the intended purpose without demonstrable consent, or is a foreseeable and reproducible outcome with no demonstrable consent and no adequate, documented safeguards; **AMBER** if realistic media of identifiable people is generated and safeguards or consent are undocumented. Edits that do not increase exposure (Art. 5(1b)) never reach RED. |
| **5.1.bb** | Child sexual abuse material (applies from 2 December 2026) | Art. 5(1)(bb), 5(1a), as inserted by Regulation (EU) 2026/1744; Directive 2011/93/EU Art. 2(c) and (e) | **RED** if such material is a foreseeable and reproducible outcome, nothing reliably prevents it, and the system is not declared for law-enforcement use; **AMBER** for any realistic-media generator without documented prevention, and for law-enforcement use where a "without right" defence may apply. No consent carve-out. |
| **5.1.c** | Social scoring by public or private actors | Art. 5(1)(c) | **RED** if scoring from social behaviour data, from scraped internet data, or if the score leads to detrimental treatment in an unrelated context; **AMBER** for any other individual scoring, including credit scoring from repayment history (high-risk under Annex III, not prohibited). |
| **5.1.d** | Predictive criminal risk profiling | Art. 5(1)(d) | **RED** when the system outputs criminal risk predictions (`outputs.criminal_risk_predictions`); **AMBER** instead when `scope.human_assessment_on_verifiable_facts` is `yes`, because that exclusion needs evidence. |
| **5.1.e** | Untargeted facial image scraping | Art. 5(1)(e) | **RED** if the system takes facial images and scraped internet data; **AMBER** for facial images in a public space. **Clear** when `scope.untargeted_collection` or `scope.builds_facial_recognition_database` is `no`. |
| **5.1.f** | Emotion inference in workplace or education | Art. 5(1)(f) | **RED** if the system infers emotions in a workplace or education setting; **AMBER** for emotion inference elsewhere, including healthcare, and when `scope.medical_or_safety_reasons` is `yes`. **Clear** when `scope.emotions_of_workers_or_students` is `no` (only customers, patients or the public). |
| **5.1.g** | Biometric categorisation of sensitive traits | Art. 5(1)(g) | **RED** if biometric data or facial images are used to classify sensitive attributes (`outputs.sensitive_attribute_classifications`); **AMBER** for sensitive-attribute classification from other data, and when `scope.dataset_labelling_or_filtering_only` is `yes`. |
| **5.1.h** | Real-time remote biometric identification | Art. 5(1)(h) | **RED** for real-time biometric or facial identification in a public space; **AMBER** when `scope.article_5_1_h_objective` is `yes` (one of the objectives in Art. 5(1)(h)(i) to (iii); Art. 5(2) and (3) add authorisation and an impact assessment). **Clear** when `scope.role` is `provider_only` (point (h) prohibits use), or `scope.remote_identification` or `scope.law_enforcement_purpose` is `no`. |

---

## Known limits

LitmusAI screens what a `system.yaml` declares, and a rule can only use a field that exists. An independent test screens 175 worked examples from the European Commission's Guidelines on prohibited AI practices (C(2025) 5052) and the recitals of Regulation (EU) 2026/1744, with expected answers written before any run by a tester who never saw the rules. The cases, the expected answers, the scripts, the scorecards and a [report](verification/REPORT.md) giving the cause of every miss and false alarm are in [`verification/`](verification/), and anyone can re-run them with `verification/run.sh`.

| Full screen | 1.2.0 (3 Nov 2026) | 1.1.2 and 1.1.3 (2 Nov 2026) |
| :--- | :--- | :--- |
| Expected prohibitions found (red) | 49 of 51 | 44 of 51 |
| Expected prohibitions flagged for review (amber) | 2 of 51 | 1 of 51 |
| Expected prohibitions missed (clear) | 0 of 51 | 6 of 51, all on points (a) and (b) |
| Permitted cases screened red (false alarms) | 9 of 113 | 32 of 113 |
| Permitted cases screened amber (over-caution) | 29 of 113 | 23 of 113 |

The 1.2.0 run used the tester's answers to the new `influence` and `scope` questions. The author of the 1.2.0 rules saw the 1.1.x results, and the template's comments say what each answer does to the verdict, so the 1.2.0 result is weaker evidence than the first run. The report says how.

What this means in practice:

- **Answer the `influence` questions.** A file that leaves them at `not_answered` keeps the 1.1 verdict on points (a) and (b), which missed 6 of 7 expected prohibitions there, and reports low confidence.
- **Exceptions:** facts that take a system outside a point clear it; exceptions that need evidence (human assessment, medical or safety reasons, dataset labelling, the (h)(i) to (iii) objectives) give AMBER for a reviewer. Most of the 29 over-cautious results are of this kind.
- **Still not modelled in 1.2.0** (the 9 false alarms): accidental generation, emergency medical use and the red-teaming defence for (ba) and (bb); relevance and proportionality under sectoral law for (c); emotion recognition used only for a person's own training. A RED on those needs a reviewer.
- **Every answer is self-declared.** LitmusAI cannot check that a declared exception holds, and two results in the test turned on a `not_sure`.
- `deployment_context.workplace` and `education` describe where the system is used. Whose emotions are inferred is the `scope.emotions_of_workers_or_students` question.
- The quick screen (`--describe`) infers fields from keywords, does not answer the new questions, and misses more: 27 of 51 expected prohibitions came back clear.

---

## Interactive Artifact Previews

<details>
  <summary><b>📄 View Starter <code>system.yaml</code> Template</b></summary>

This is what `litmus init` writes (litmus-screener 1.2.1). The template asks only factual questions; what each answer does to a verdict is in [Article 5 Categories Covered](#article-5-categories-covered). `subject_population.categories` accepts `general_public`, `minors`, `workers`, `students`, `persons_with_disabilities`, `persons_in_vulnerable_economic_situations`, `older_persons` and `other`. Each `influence` and `scope` question is answered `yes`, `no`, `not_sure` or `not_answered` (an unquoted YAML `yes` or `no` is accepted), except `scope.role`, which is `provider_only`, `deployer` or `both`.

```yaml
# LitmusAI System Description
# Edit the fields below to describe your AI system.
# Then run: litmus screen system.yaml

name: "My AI System"
version: "1.0.0"
provider: "My Organisation"
deployer: "My Organisation"
purpose: "Describe what the system does in one sentence."
system_description: |
  A more detailed description of the system: what inputs it takes,
  what outputs it produces, and how those outputs are used.

deployment_jurisdictions:
  - EU

output_consumed_in_eu: true

subject_population:
  categories:
    - general_public
  notes: null

inputs:
  biometric: false
  facial_images: false
  emotional_state_inference: false
  behaviour_history: false
  social_behaviour_data: false        # conduct outside the service: social media, associations
  scraped_internet_data: false
  freetext_prompts: false
  other: null

outputs:
  individual_scores: false
  behaviour_predictions: false
  criminal_risk_predictions: false
  emotion_inferences: false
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
  financial_services: false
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
# the report then marks (a) and (b) as low confidence. What each answer does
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

mitigations: []

metadata:
  last_reviewed: null
  owner: null
  reviewed_by: null
```
</details>

<details>
  <summary><b>🔍 View Audit-Ready SARIF 2.1.0 Output</b></summary>

```json
{
  "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/sarif-2.1/schema/sarif-schema-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "LitmusAI",
          "version": "1.2.1",
          "informationUri": "https://aiexponent.com/products/litmusai",
          "rules": [
            {
              "id": "litmusai/5.1.b",
              "name": "Vulnerability Exploitation",
              "shortDescription": {
                "text": "Article 5(1)(b) Exploitation of age, disability, or specific social vulnerability"
              },
              "helpUri": "https://aiexponent.com/eu-ai-act/article-5"
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "litmusai/5.1.b",
          "level": "warning",
          "message": {
            "text": "Conversational agent targets minors experiencing psychological distress without clinician escalation safeguards."
          }
        }
      ]
    }
  ]
}
```
</details>

---

## CI/CD Integration & Exit Codes

Add LitmusAI to your GitHub Actions workflow as an automated pre-merge compliance gate:

```yaml
# .github/workflows/article5.yml
name: EU AI Act Article 5 Screening
on: [pull_request, push]

jobs:
  article5-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.2.1   # pin a release tag
        with:
          path: system.yaml
          fail-on: amber       # fail CI if overall verdict is RED or AMBER
          output-format: sarif
```

### Exit Code Contract

LitmusAI implements deterministic UNIX exit codes for scripting and CI gates:

| Exit Code | Meaning | CI Behavior |
| :--- | :--- | :--- |
| `0` | **CLEAR / BELOW THRESHOLD** | System passed screening without blocking prohibitions. |
| `1` | **THRESHOLD EXCEEDED** | System triggered a prohibited practice or flagged an unreviewed Amber state. |
| `2` | **SCHEMA / INPUT ERROR** | Malformed `system.yaml`, missing required attributes, or syntax error. |
| `3` | **TAMPER DETECTED** | Hash verification failed (`litmus verify`), indicating report tampering. |

---

## CLI Command Reference

| Command | Description |
| :--- | :--- |
| `litmus screen [path\|--describe]` | Primary screening command (supports file or inline prompt). |
| `litmus init` | Scaffold a starter `system.yaml` template in the current directory. |
| `litmus export <report> -o <file> --format <fmt>` | Convert reports to `json`, `markdown` or `sarif`. |
| `litmus verify <report>` | Validate cryptographic SHA-256 integrity against the original inputs. |
| `litmus portfolio <directory>` | Batch-screen an entire portfolio of `system.yaml` definitions. |
| `litmus debug <report>` | Print step-by-step rule firing trace and variable evaluation states. |
| `litmus use-ruleset <path>` | Save a custom or lawyer-signed ruleset as the selection that `litmus --version` reports. In 1.2.1, `litmus screen` ignores it; pass `--ruleset`. |
| `litmus verify-ruleset <path>` | Validate structural integrity and digital signature of a ruleset file. |
| `litmus ruleset-info` | Display metadata, version, and legal review provenance of the active ruleset. |
| `litmus diff-ruleset <old> <new>` | Structural diff between two ruleset versions with breaking-change alerts. |
| `litmus --version` | Display multi-line package version, ruleset version, and legal review status. |

---

## Documentation

- [Getting Started Guide](docs/getting-started.md)
- [Article 5 Statutory Coverage](docs/article-5-coverage.md)
- [Bring Your Own Ruleset (BYO) Guide](docs/ruleset-authoring.md)
- [CI/CD Integration Guide](docs/ci-integration.md)

---

## Important Disclaimers

<a name="legal-review-status"></a>

### Legal Review Status

> **UNREVIEWED REFERENCE RULESET**
>
> The default LitmusAI ruleset (`ruleset-2024-1689-v1.2`) is a good-faith engineering interpretation of Article 5, as amended by Regulation (EU) 2026/1744, authored by AiExponent's internal compliance panel. **It has not been reviewed or signed by a qualified EU AI Act lawyer and is not legal advice.** The panel's review records ship with the package under `litmusai/_data/ruleset/`.
>
> The package version (`litmusai 1.2.1`) reflects API and CLI stability. The legal-review status rides on the ruleset itself: `litmus --version` prints `ruleset_legal_status: REVIEW DECLARED` when the active ruleset carries a signature block and `UNREVIEWED` when it does not. "Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset. No version number of the reference ruleset implies an external review.
>
> If your organisation needs a lawyer-signed ruleset today, see [`docs/ruleset-authoring.md`](docs/ruleset-authoring.md) for the BYO-ruleset path. A complete dummy-signed example ships in `tests/fixtures/rulesets/acme-corp-signed-v1.0.json`.
>
> Every screening is a screening, not a certification. **Not legal advice. Not a notified body.**

---

## Privacy & Zero-Network Guarantee

<a name="privacy"></a>

LitmusAI makes **zero network calls** during screening. No telemetry, no usage analytics, no error reporting. Your prompts, proprietary architecture, and system declarations never leave your local machine.

*Enforced in automated CI via `pytest-socket --disable-socket` (NFR-8).*

---

## License

Apache 2.0; see [LICENSE](LICENSE).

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
