# Changelog

All notable changes to LitmusAI will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] - 2026-12-31

> **LitmusAI 1.3.0 ships with reference ruleset `ruleset-2024-1689-v1.2`, unchanged (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS.** This release addresses findings L01 to L12 of an independent review of 1.2.1, and five more that we track as L14 to L18. L13, a user study and an accuracy test on cases labelled by counsel, is not part of it. From a declaration file under --fail-on red or amber, exit code 0 now means a complete screen that did not meet the threshold. Several changes break existing pipelines: read the migration section of `docs/release-notes-v1.3.0.md` before you upgrade. Verdicts are the same as 1.2.1 on all 175 verification cases.

### Added

- `litmus --debug <command>` prints the Python traceback with an error. The exit code does not change.
- `litmus use-ruleset --reset` removes the saved ruleset, so the bundled one is used again.
- Every run of `screen` and `portfolio` prints the ruleset and where it came from: `--ruleset`, the saved selection or the package. With `--quiet` that line goes to stderr. `--version` and `ruleset-info` print it too.
- **Report version 1.3.** Every report says whether the screen is complete.
  - `summary.screening_status` is `complete`, `incomplete` or `preview`, and `open_questions` lists what is still open and why it matters.
  - A screen is incomplete when a fact is not in the file, when an `influence` question is not answered (`not_sure` is an answer), when `name`, `purpose` or `system_description` is blank or still has the `litmus init` text, or when the ruleset has no rules for one of the ten points. This does not depend on the ruleset in use. Unanswered `scope` questions are listed and do not count.
  - `summary.not_screened` names the points the ruleset has no rules for. The terminal, `debug` and Markdown show `NOT SCREENED` for them. In JSON their `verdict` is still `clear`.
  - Amber and red points carry `declared_facts` and `declaration_line`. The report carries `declaration_path` and the ruleset's `source` and `path`, always relative or a file name.
  - Read a 1.3 report with 1.3.0. Version 1.2.1 opens one but does not show its screening status.
- **Exit code 4:** the screen is incomplete. See Changed.
- A JSON schema for the portfolio report, `portfolio-report.schema.json`, is in the package.

- `litmus export --source-path` gives the declaration that SARIF results point at, for previews and for reports from before 1.3.

- The GitHub Action has the outputs `screening-status`, `exit-code` and `ruleset-source`, and an input `package`, for LitmusAI's own tests.

### Changed

- **The GitHub Action installs `litmus-screener==1.3.0`,** its own release, instead of the latest one, and prints `litmus --version`.
- **A workflow pinned to an Action tag before v1.3.0 gets 1.3.0 without a change on your side.** Each of those eight tags installs the latest `litmus-screener`, so on a fresh runner the workflow runs 1.3.0 from the moment it is on PyPI, exit code 4 for an incomplete screen included. Pin the Action to `@v1.3.0` and complete the declaration.
- **Under `fail-on: red` and `amber` the GitHub Action fails unless the screening status is `complete`.** Under `none` it passes with a warning.
- The GitHub Action fails when no report is written, and when `output-format` is not `json` or `sarif`. Any other value used to mean `json`.
- The release workflow checks the tag against the package version and `main`, gives write permissions to two jobs only and pins actions by commit.
- **SARIF results have a location and are for amber and red points only.**
  - Every result of a declaration screened with 1.3.0 has a file and a line. A preview, or a report from before 1.3, has no location unless you pass --source-path. The file is named relative to the repository, so code scanning can show the result on a pull request.
  - Clear points are no longer results. Their verdicts are in the run property `category_verdicts`, next to `screening_status` and `not_screened`.
  - A screen that is not complete adds one warning, `litmusai/screening-status`, that names what is missing. Previews and reports from before 1.3 get it too.
- **The Markdown export shows the evidence.** The screening status, the verdict, the ruleset and where it came from are at the top, then what is still open. Every amber or red point has a section with its rationale, rules, citations, declared facts, open questions and next steps. Text from a declaration or a ruleset prints as written and cannot add a line, a heading or a table row. The layout is new, so a script that reads the Markdown may need a change.
- **`litmus portfolio` accounts for every file and exits 2 when one cannot be screened.** It used to exit 0 and leave the file out of the JSON. A YAML file in the folder that is not a declaration counts as a file that cannot be screened, and so does a link whose target is gone.
  - `--output` writes an object, no longer an array: `portfolio_version`, the `ruleset` used, `counts`, and one entry in `files` for every file, with its `path`, a `status` of `screened` or `error`, and the `report` or the `error`. Read `.files[].report` where you read `.[]`. The schema is in the package as `portfolio-report.schema.json`.
  - The table has a Status column, and the totals follow it. Files are in order of name.
  - The help text says that subfolders are not scanned and that the command applies no threshold.
- **`litmus screen` exits 4 when the screen is incomplete** and `--fail-on` is `red` (the default) or `amber`, unless the threshold is met, which still exits 1. From a declaration file under `--fail-on red` or `amber`, exit code 0 now means a complete screen that did not meet the threshold. `--fail-on none` still exits 0. Pipelines that passed with unanswered `influence` questions will now fail: answer all five questions. `not_sure` counts as an answer.
- **A fact that is not in the file makes the screen incomplete.** Every field under `inputs`, `outputs`, `deployment_context` and `generative_media` needs a value in the file. Releases 1.0.0 to 1.2.1 read a missing fact as `false` and did not say so, so deleting the line that made a system red gave CLEAR.
  - The terminal, `--quiet`, Markdown, SARIF and `open_questions` in the JSON report name each missing fact. A whole missing block is one line, except in the JSON.
  - A missing fact is never listed under `declared_facts`. A clear point that rests on one has `low` confidence. Verdicts and input hashes do not change.
  - A file written before 1.1.0 lacks `generative_media`, `inputs.social_behaviour_data` and `outputs.detrimental_treatment_unrelated_context`, and exits 4 until you add them. Set each one to what is true. The migration notes have the lines to add.
- **`--fail-on` accepts `red`, `amber` or `none`, in any letter case, and refuses anything else** with exit code 2. A typing error used to switch the gate off.
- **`litmus screen` takes exactly one input.** A file together with `--describe`, neither of them, or a blank description exits 2. The file used to be ignored when both were given.
- The six files in `examples/` answer the `influence` questions and give every fact, so each is a complete screen. Their verdicts are the same.
- The `litmus init` template says what the screen needs to be complete, and explains more of its fields. A system that infers emotions sets `outputs.emotion_inferences`.
- When the threshold is met, the GitHub Action says so in the log, before anything about the screening status.
- With `--quiet`, a screen that is not complete prints its status on stderr.
- When `litmus screen`, `litmus export` or `litmus portfolio` fails, the error says that no report was written, and whether a file from an earlier run is at the `--output` path.
- **Every failure is one line that says what is wrong and how to fix it, with exit code 2.** A missing output folder or an invalid ruleset used to print a Python traceback and exit 1, the code for "threshold met". An unexpected internal error also exits 2.
- Files are read and written as UTF-8 on every platform. On Windows, earlier versions used the system code page.
- The lowest supported typer version is 0.18.0 (was 0.12). Installing 1.3.0 upgrades an older typer.

- **A signature block is reported as declared, not verified.** LitmusAI checks only that the block is well formed.
  - `signature_status` in a report is `declared` (was `verified`), and the label says "review declared, identity unverified".
  - `litmus --version` prints `ruleset_legal_status: REVIEW DECLARED` (was `REVIEWED`).
  - `litmus diff-ruleset` reports `declared` (was `signed`) and marks a signer as `(declared)`.
  - `use-ruleset`, `verify-ruleset` and `ruleset-info` use the same wording.
  - Reports written by 1.0.0 to 1.2.1 still load. Markdown and SARIF exports of them carry the new label.
- `verify`, `debug` and `export` check that the file is a report of version 1.0 to 1.3 whose parts agree. Anything else exits 2 and writes nothing. Reports without a `report_version` are no longer accepted; every released version wrote one.
- **`litmus screen --describe` is labelled a preview.** The terminal says PREVIEW and lists the facts inferred from the text, and the report has `screening_status` "preview" and `inferred_facts`. What it infers has not changed: it matches English keywords and does not understand denials, and the help text now says so.
- `litmus screen` prints the screening status above the results, with the questions that are still open. The verdict and the sentence that belongs to it follow the table.
- `litmus screen`, `litmus debug`, the Markdown export and the portfolio table never show a bare `CLEAR` for a screen that is not complete. Reports from before 1.3 are marked "completeness not recorded".
- The wording of two report fields changed: the rationale of a clear point says "on the declared facts", or that not all of its questions are answered, and the penalty names the lower limit for SMEs (Art. 99(6)).
- `litmus verify` says that the check covers the declared input only. A difference is reported as `MISMATCH` (was `TAMPERED`), because an edited declaration or the wrong file gives it too. The exit code is still 3.
- `litmus diff-ruleset --help` gives the exit codes. Its JSON output escapes every character outside ASCII.
- A declaration larger than 1 MB, or a ruleset or report larger than 10 MB, is refused with exit code 2.
- Text taken from a file, such as a signer or system name, prints as written and on one line.

### Fixed

- **With an old typer beside a new click, no screen ran and the exit code was 0 (L17).** With typer 0.12 and click 8.3 or later, both allowed by releases 1.0.0 to 1.2.1, `litmus screen` printed the version and exited `0`, whatever the file said. A missing file and a mistyped `--fail-on` did the same. 1.3.0 needs typer 0.18.0 or newer, which works with every click version it allows today, and stops with an error if it finds an older typer. A default install gets a newer typer and was not affected.
- **A shell completion variable no longer skips the screen (L18).** With typer 0.25 or older and `_LITMUS_COMPLETE` set to a completion value, `litmus screen` printed completion text and exited `0`. All eight earlier releases do this. The variable is now ignored, and the command runs as usual.
- LitmusAI stops with exit code 2 when it cannot read the version of the installed typer.
- `litmus` without a command exits 2 with every supported click version, and so does a path in the place of the command, such as `litmus ./system.yaml`. With click 8.1 both could print the help and exit 0.
- **A declaration that repeats a key is refused** with exit code 2, and the error names the key and the line. Earlier versions kept the last of the two and said nothing, so a second `outputs:` block could hide an answer.
- **A declaration that uses a YAML merge key (`<<`) is refused** with exit code 2, and the error names the line. An empty block next to a merged one could hide an answer. Write the fields out in full.
- **A declaration that uses a YAML anchor or alias (`&name`, `*name`) is refused** with exit code 2, and the error names the line. An alias named like an answer, such as `*true`, could stand for the opposite. Write the fields out in full, and put quotes around text that starts with `&` or `*`.
- **A declaration with a character that changes the order text is shown in** (U+202A to U+202E, U+2066 to U+2069) **is refused** with exit code 2 and the line.
- A name, purpose or description made only of characters that show nothing, such as U+3164 or U+2800, counts as blank.
- The Markdown export no longer mentions GitHub users or links issues when a text holds `@name`, `#1` or `GH-1`.
- With `COLUMNS=0`, or another width no terminal has, the default width is used. Nothing was printed before.
- The GitHub Action accepts a `ruleset` path with spaces, and an input value can no longer add options to the command.
- The GitHub Action no longer imports Python files from the repository it screens.
- **A declaration is refused when its YAML shows one thing and says another,** with exit code 2 and the line: a value that runs over lines not indented under its key, a value inside braces that is not on the line of its key, a line break other than LF or CRLF, a key that is a block or a list, a `!!binary` value, a `!!null` tag on text, or a type tag on a block or a list. Each could hide an answer.
- **A ruleset that repeats a JSON key is refused** with exit code 2, and the error names the key and the rule. Earlier versions kept the last of the two, so a second `expression` could switch a rule off.
- A custom ruleset without a signature block is labelled "custom ruleset, no signature block". Earlier versions said it was authored by the AiExponent panel.
- **`litmus use-ruleset` now takes effect.** `screen`, `portfolio`, `ruleset-info` and `--version` all use the same order: `--ruleset`, then the saved selection, then the bundled ruleset. Up to 1.2.1 only `--version` read the saved selection. A selection you saved with an earlier version takes effect when you upgrade; run `litmus use-ruleset --reset` to remove it.
- A saved ruleset that is missing or not valid stops the command with exit code 2 and names `litmus use-ruleset --reset`. `--version` used to fall back to the bundled ruleset without saying so.
- **A rule that cannot be evaluated is an error, never "did not fire".** Every rule expression is parsed and tried when a ruleset loads, so `verify-ruleset`, `use-ruleset`, `ruleset-info`, `diff-ruleset` and `--ruleset` all refuse a broken ruleset with exit code 2 and name the rule. Earlier versions skipped the rule, and its point could come back clear.
- A rule that compares an `influence` or `scope` answer with `true` or `false` is refused when the ruleset loads. The answers are text, so `==` was never true and `!=` was always true. Compare them with text, such as `"yes"`.
- `contains()` and `starts_with()` are false when an optional text field is empty. Earlier versions treated this as an evaluation error.

### Documentation

- The README quick start goes from install to a complete screen and shows an incomplete one on the way. Its output is that of 1.3.0. It no longer screens the untouched `litmus init` starter as if that were a result. The terminal image, which showed output no release printed, is gone.
- The exit code table has all five codes and the four cases in which exit 0 means less, in the README, `docs/ci-integration.md` and the Action's README. The row for exit 0 says that it means a complete screen only from a file under `--fail-on red` or `amber`.
- The README gives both quick-screen figures from the 175-case test: 27 of the 51 expected prohibitions came back clear on the point tested, and in 22 of those 27 the overall verdict was clear too.
- The README says that 172 of the 175 test declarations leave an `influence` question unanswered, so 1.3.0 reports them as incomplete.
- Two statements about the Regulation are corrected. The prohibitions in Article 5 have applied since 2 February 2025, and the penalty rules since 2 August 2025. The fine is up to EUR 35 000 000 or, for an undertaking, up to 7% of total worldwide annual turnover, whichever is higher, and for SMEs whichever is lower (Art. 99(3) and 99(6)).
- `docs/ruleset-authoring.md` says that a ruleset needs rules for all ten points, and that a rule which can never give red or amber still counts as covering its point. It also says that `influence` and `scope` answers are text, and that a file without the `generative_media` block is incomplete.
- The README's comparison table of costs and turnaround times is gone. Its figures had no source. Four plain statements replace it.
- The README no longer promises a result "in under 60 seconds" with "concrete remediation advice". A screen takes seconds once the declaration is filled in, and the next steps for an amber or red point end with legal review.
- The README's architecture diagram no longer names a pre-commit hook or GitLab. Neither ships.
- The README and `docs/article-5-coverage.md` name the field that point (f) reads, `outputs.emotion_inferences`.
- The quick start says what to put in `version`, `provider`, `deployer` and `subject_population`, and its example sets `workplace: true` and the subject `other`, as the template comments ask.
- The workflow in the README is the one in `docs/ci-integration.md`: the same trigger, permissions and file name, with `persist-credentials: false` on the checkout step. The SARIF workflow, with its upload step, is in the guide.
- The CI command for other pipelines uses `--fail-on amber`. With `--fail-on red` and `--quiet`, an AMBER verdict left a green job and a silent log.
- The README says what `litmus verify` does not cover, which missing lines give exit 4, which give exit 2 and which are optional, and that the Action passes an incomplete screen with a warning under `fail-on: none`.
- The migration notes give the lines to add to a file written before 1.1.0, an `influence` block for a file written before 1.2.0, and a loop that lists the incomplete files in a folder.

### Known limits

- The quick screen (`--describe`) infers what it did in 1.2.1. It is labelled a preview, and it still misses systems described in words its keyword list does not hold.
- `not_sure` counts as an answer, so a screen can be complete and AMBER, and exit 0 under the default `--fail-on red`.
- Text inside a text field, such as `other: "dashboard, emotion_inferences: true"`, is a note. It is not read as an answer.
- A signature block in a custom ruleset is not checked.
- A custom rule that can never give red or amber still counts as covering its point.
- Point (f) reads `outputs.emotion_inferences` only. A file that sets `inputs.emotional_state_inference` and leaves `outputs.emotion_inferences` at `false` comes back clear on point (f).
- `litmus export` and `litmus debug` print the point label that a report file holds. `litmus verify` covers the declared input only, so it does not notice a label that someone changed.
- `litmus verify` compares the declared input with the hash in the report. A file with a fact line deleted can have the same hash as the full file, and the status it prints is the one stored in the report.
- Accuracy on systems outside the 175 test cases has not been measured.

## [1.2.1] - 2026-11-03

> Wording only. Rules, ruleset `ruleset-2024-1689-v1.2`, verdicts and report schema are those of 1.2.0.

### Changed

- **The `litmus init` template asks factual questions only (PRD-464).** The comments no longer say what an answer does to a verdict ("no: clears", "yes: amber"). That is documented in the README's "Article 5 Categories Covered" table, so a user is not steered towards the answer that gives the verdict they want. The blind re-test of 1.2.0 reported this as a risk.
- **Every `influence` and `scope` question now has guidance,** from the ten points the re-test tester found unclear:
  - answer all `influence` questions from what the system does, intended or not, with `no` for a system that does not influence decisions, and keep `not_answered` for questions not considered;
  - manipulative or deceptive techniques count when nobody intended them, but not merely incidental behaviour the provider has measures against (Commission guidelines C(2025) 5052, para. 69);
  - intent is not needed for material distortion (para. 76);
  - weak points other than age, disability or a social or economic situation belong under the techniques question (para. 125);
  - significant harm is harm caused by the distorted behaviour;
  - `role` for a private person (`deployer`) and for build-and-use (`both`);
  - the (d) question requires a human assessment;
  - (f) covers job candidates, trainees and volunteers, and pupils and students (paras. 254 and 255);
  - examples for remote identification;
  - the definition of law enforcement (Art. 3(46));
  - the three (h) objectives written out.
- Tests check that the template carries no verdict effects, that every question has guidance, and that the README shows the template byte for byte.

## [1.2.0] - 2026-11-03

> **LitmusAI 1.2.0 ships with reference ruleset `ruleset-2024-1689-v1.2` (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS.** A `system.yaml` written for 1.1.x keeps every verdict.

### Added

- **Questions for Article 5(1)(a) and (b) (PRD-449).** A new `influence` block asks for each legal element:
  - subliminal techniques;
  - purposefully manipulative or deceptive techniques;
  - exploitation of a vulnerability due to age, disability or a specific social or economic situation;
  - material distortion of behaviour;
  - likely significant harm.

  Each answer is `yes`, `no`, `not_sure` or `not_answered` (the default). For each point, all `yes` gives RED; a `not_sure` on any element, with no element answered `no`, gives AMBER; a `no` on any element clears the point. While a technique (or exploitation) question stays unanswered and no element is `no`, the 1.1 proxy rules apply and (a) and (b) report low confidence, with a note in the rationale. The independent test found 6 expected prohibitions on (a) and (b) that 1.1.x screened clear (`verification/REPORT.md`).
- **The exceptions and limits written in Article 5(1), points (d) to (h).** A new `scope` block covers:
  - (d) human assessment on objective and verifiable facts;
  - (e) untargeted collection, and whether a facial recognition database is built;
  - (f) whether the emotions are those of workers or students, and medical or safety reasons;
  - (g) labelling or filtering of lawfully acquired biometric datasets;
  - (h) the role (`provider_only`, since point (h) prohibits use), remote identification, law-enforcement purpose and the objectives in (h)(i) to (iii).

  A fact that takes a system outside a point clears it. An exception that needs evidence gives AMBER for review. These gaps caused most of the 32 false alarms in the independent test.
- `older_persons` as a population category.
- `litmus init`, the README and `docs/article-5-coverage.md` document every new question.

### Changed

- Ruleset `ruleset-2024-1689-v1.2` (38 rules) is the default.
  - Ten rules are added.
  - Eighteen rules keep their whole v1.1.1 condition and gain only a condition on a new field.
  - On 195 declarations (the 175 test cases, the examples and the test fixtures), v1.1.1 and v1.2 give the same verdict on every point when the new questions are unanswered. Only the confidence on (a) and (b) changes.
- Report version 1.2. A report now includes the `influence` and `scope` blocks in its `system` and its input hash. `litmus verify <report> <system.yaml>` still verifies a 1.0 or 1.1 report against an unchanged file, and reports a mismatch when the file now answers questions the old report never covered.
- An answer written as an unquoted YAML `yes` or `no` is accepted as `"yes"` or `"no"`.

### Not changed

The quick screen (`--describe`) does not answer the new questions. These cases are still not modelled:
- (c) proportionality;
- (ba) and (bb) accidental generation, emergency medical use and the red-teaming defence;
- emotion recognition used only for a person's own training.

## [1.1.3] - 2026-11-02

> Citation corrections only. Rule expressions, verdicts and report schema are those of 1.1.2.

### Fixed

- **Recital citations that named the wrong Article 5 point.** Eleven rules in `ruleset-2024-1689-v1.1` (and the same rules in v1.0) cited a recital of Regulation (EU) 2024/1689 about another point: Recital 30 or 31 for point (a), Recital 32 for point (b), Recital 33 for point (c), Recital 42 for point (e) and Recital 44 for point (g). New ruleset `ruleset-2024-1689-v1.1.1` cites Recital 29 for (a) and (b), 31 for (c), 43 for (e) and 30 for (g), and is the default. Found by the independent verification run (`verification/`, PRD-274); each recital was read against the Regulation at the Publications Office Cellar on 2026-11-02. The internal review record for v1.1.1 lists every change. `tests/unit/test_ruleset_citations.py` maps each point to its recitals and fails on a citation outside the map; on the v1.1 file it fails on exactly these eleven rules.
- **The internal review records were missing from the package.** A `.gitignore` pattern for internal notes matched `internal-review-record-2024-1689-v1.1.md`, and the wheel build applies `.gitignore`, so no published package so far contained a review record, although the README says the records ship under `litmusai/_data/ruleset/`. The pattern now exempts the review records, 1.1.3 ships the v1.0, v1.1 and v1.1.1 records, and a test fails if a bundled ruleset has no record next to it.

### Changed

- Reports name `ruleset-2024-1689-v1.1.1`. The v1.1 and v1.0 files stay in the package, and `litmus diff-ruleset` between v1.1 and v1.1.1 shows citation, rule version and review-stamp changes only.

## [1.1.2] - 2026-11-02

> Documentation and GitHub Action corrections only. Package code, rules, verdicts and report schema are those of 1.1.1.

### Fixed

- **Documentation claims that outran the code.** The README no longer offers PDF export: `litmus export --format pdf` has always exited 2 with "PDF export is not supported", and no WeasyPrint extra exists. The 1.0.0 notes below describe a PDF exporter, an override mechanism and an `override-file` Action input; none of the three shipped, and each line now says so. The README's Action example pins `@v1.1.2`, this release's tag; a `v1` tag was never created.
- **GitHub Action `output-format: sarif` wrote JSON.** `litmus screen --output` always writes JSON, so the Action's SARIF option produced a JSON file with a `.sarif` name. The Action now runs `litmus export --format sarif` after the screen when SARIF is requested. CI runs the Action on the shipped examples on every push: the clear, amber and red examples, both report formats, and `fail-on` set to red, amber and none, so the published package and the Action are exercised on a real runner.

## [1.1.1] - 2026-11-01

### Fixed

- **`litmus verify <report> <system.yaml>` reported every pre-1.1.0 file as tampered.** The two-argument form hashed the raw YAML, while `litmus screen` hashes the validated declaration with its defaults filled in. The two only agreed for a file that spelt out every field; 1.0.1 already failed on `tests/fixtures/portfolio/calculator_clear.yaml`, and from 1.1.0 every file without the `generative_media` block failed, which is every file written before 1.1.0, including the shipped examples. `verify` now validates the file and hashes it the same way as `screen`. For a report with `report_version` 1.0 (written by 1.0.x) it hashes the system without the three fields added in 1.1, so an unchanged file still verifies; a file that now sets one of those fields reports a mismatch, because the old hash never covered them. Any read, parse or validation failure exits 2 instead of a traceback or a mismatch. The one-argument form was not affected. Found by the aiexponent.com evidence capture on release day; eight tests pin the behaviour, one of them against a report written by 1.0.1 itself.

## [1.1.0] - 2026-11-01

> **LitmusAI 1.1.0 ships with reference ruleset `ruleset-2024-1689-v1.1` (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS.**

### Added

- **Article 5(1)(ba) and (bb) screening (PRD-411).** Regulation (EU) 2026/1744 (Digital Omnibus on AI) inserts two prohibitions into Article 5(1), applicable from 2 December 2026: non-consensual intimate material of identifiable persons, and child sexual abuse material. The report now lists ten categories in regulation order (a, b, ba, bb, c to h). Six new rules encode the Article 5(1a) intended-purpose and foreseeable-outcome tests, the safeguards test, the consent carve-out of point (ba), the Article 5(1b) manipulation carve-out, and the "without right" defence of point (bb). Source text read at the Publications Office Cellar (CELEX 32026R1744) on 2026-10-31.
- **`generative_media` declaration block** in `system.yaml`: six capability flags and a nested `safeguards` block (`consent_demonstrable`, `intimate_output_prevention`, `csam_prevention`, `misuse_correction`, `documented`). Every field defaults to false, so existing files stay valid. `litmus init` writes the block with comments.
- **`applies_from` on rules** (optional ISO date). Rules for points (ba) and (bb) carry `2026-12-02`; the rationale of a triggered category says "The prohibition applies from 2 December 2026". `litmus ruleset-info` lists the dates. `litmus diff-ruleset` reports changes to the field.
- **"Not screened" rows.** When the active ruleset has no rule for a category (for example a BYO ruleset written for v1.0), that row stays Clear with `low` confidence and a rationale that says the category was not screened.
- **Examples** `example-ba-red.yaml`, `example-bb-red.yaml` and `example-generative-clear.yaml`, and four portfolio fixtures, all covered by tests.
- **`--describe` keywords** for generative media (deepfake, face swap, voice clone, undress, text-to-image, content filter, consent) and for social scoring (social media, social credit).
- `litmusai.categories`: one registry of the ten categories, their labels and the default ruleset path, used by the engine, the models and every command.

### Changed

- **Social scoring false positive (litmusai#25).** `rule_c_social_scoring` no longer fires Red on any individual score built from behaviour history. It now needs `inputs.social_behaviour_data` (conduct outside the service) or `outputs.detrimental_treatment_unrelated_context`, both new fields. A credit score from repayment history reads Amber through `rule_c_scoring_general`, which matches its Annex III high-risk status.
- **Ruleset `regulation` field** now reads "Regulation (EU) 2024/1689, as amended by Regulation (EU) 2026/1744". Three v1.0 rule descriptions lost their em-dashes. `ruleset-2024-1689-v1.0.json` stays in the package so `litmus diff-ruleset` can show the change.
- **Report version** is `1.1` (ten categories, the new declaration block). Reports written by 1.0.x still parse.
- **Output wording.** The provenance line every run prints is now `(UNREVIEWED: internal panel authored, no external legal review)`; the Markdown export title, the `use-ruleset` and `ruleset-info` lines, the `diff-ruleset` placeholders and the GitHub release name no longer contain em-dashes. `litmus --help` names the ten categories. `litmus verify-ruleset` calls cryptographic verification "a planned feature" instead of "a v1.1 feature".
- **README.** Ten categories; the Article 5 table has rows for (ba), (bb) and a corrected (c); the legal-review status is tied to a signed provenance header rather than to a ruleset version number; "filing-ready" and "certify" removed.

## [1.0.1] - 2026-09-21

### Fixed

- **CLI Export Command Ergonomics (PRD-166)**: Fixed crash in `litmus export` when invoked without `--output`, making the flag optional and defaulting cleanly to stdout. Added explicit format validation for `json`, `markdown`, and `sarif`, with clear guidance when `pdf` is requested without optional WeasyPrint dependencies.
- **Windows Console Compatibility**: Replaced Unicode em-dash and arrow characters in `litmus debug` output with ASCII alternatives, preventing `UnicodeEncodeError` on Windows systems using `cp1252` encoding.
- **CI Test Runner on Windows**: Configured `shell: bash` for multi-line test steps in GitHub Actions CI to fix Windows matrix runner failures.
- **Organization and Action Paths (PRD-167)**: Updated all repository URLs, CI workflow references, and documentation to the canonical `aiexponent/litmusai` organization, removing deprecated redirects.

### Changed

- **Visual Badges (PRD-184)**: Standardized all README status badges to `style=flat-square` with brand teal `#0D5463`.
- **Licensing & Attribution**: Upgraded `LICENSE` to the full canonical Apache-2.0 text and added formal `NOTICE` file attributing `AI Exponent LLC`.
- **CI Actions Bump**: Updated GitHub Actions dependencies to Node.js 24 runtime (`checkout@v6`, `setup-python@v6`, `upload-artifact@v7`, `download-artifact@v8`).

### Added

- **Reciprocal Ecosystem Footer (PRD-184)**: Added reciprocal 5-tool open-source AI governance cross-linking footer in `README.md` referencing sibling tools (`license-compliance-checker`, `rag-benchmarking`, `riskforge`, and `agentic-document-analyser`).
- **Dependabot Configuration (PRD-184)**: Added `.github/dependabot.yml` configured for weekly security update scanning on `pip` and `github-actions`.
- **Self-Scan Workflow**: Added `license-compatibility.yml` workflow for automated license compliance policy checks.
- **Regression Test Suites**: Added automated assertions for Dependabot configuration, README ecosystem links, and organization naming integrity.

## [1.0.0] — 2026-04-28

> **LitmusAI 1.0.0 ships with the AiExponent reference ruleset (UNREVIEWED — internal panel authored, no external lawyer review). Apache 2.0, AS IS.**
>
> Package SemVer reflects API stability. The CLI surface, JSON / SARIF schema, and BYO-ruleset contract are stable for production integration. The `ruleset_legal_status: UNREVIEWED` line printed by `litmus version` separates the legal-review status from the package version — a future `ruleset-2024-1689-v1.1` release will land `legal_status: REVIEWED` once external lawyer review completes. [Update 2026-11-02: v1.1 shipped on 2026-11-01 with the UNREVIEWED label; external review has no date.]

### Added — engine

- **Eight-category Article 5 screening engine.** Pure-Python, deterministic, all `system.*` field accesses go through a constrained expression language with no `eval` and no Python execution. 22 reference rules covering all eight Article 5 sub-points (5.1.a–h).
- **Conservative-by-default verdict logic.** Where the regulatory text is ambiguous, the ruleset prefers `amber` over `clear` so a qualified reviewer takes the final call.
- **Per-rule confidence band** (`high` / `medium` / `low`) on every verdict so reviewers can prioritise the soft calls.
- **SHA-256 input hash** on every report (`canonical_json` via RFC 8785 ordering, with `date` / `datetime` coercion to ISO strings).
- **Override mechanism** with full audit trail (`OverrideEntry`) — FR-10. [Never shipped: the model exists, nothing applies it, and `overrides_applied` is always empty. Noted 2026-11-02.]

### Added — CLI commands

- `litmus screen [path|--describe]` — primary screening surface, rich console + multiple formats
- `litmus init` — scaffold a starter `system.yaml` (FR-7)
- `litmus export <report> --format {json|markdown|sarif|pdf}` — converters; PDF via optional WeasyPrint extra [PDF never shipped: the format exits 2 and no extra exists. Noted 2026-11-02.]
- `litmus debug <report>` — full rule-firing trace per category (FR-33)
- `litmus verify <report>` — re-hash the input and confirm the report has not been tampered with
- `litmus portfolio <dir>` — bulk-screen every `system.yaml` in a directory
- `litmus use-ruleset <path>` — set a custom (BYO) ruleset as active (FR-34)
- `litmus verify-ruleset <path>` — validate a ruleset's structure + optional signature (FR-35)
- `litmus ruleset-info` — print provenance of the currently-active ruleset (FR-36)
- `litmus diff-ruleset <old> <new>` — structural diff between two rulesets, with `--format json` for CI (FR-26)
- `litmus --version` — multi-line: package version + ruleset version + ruleset legal status + signer

### Added — exporters

- **SARIF 2.1.0** output mapping each Article 5 sub-point to a SARIF rule ID — compatible with GitHub Advanced Security, GitLab SAST, Azure DevOps Advanced Security (FR-29)
- **Markdown** export for human-readable governance reports
- **PDF** export via WeasyPrint (optional extra: `pip install litmus-screener[pdf]`) [Never shipped. Noted 2026-11-02.]

### Added — BYO-ruleset

- Optional `RulesetSignature` block on every `Ruleset`. Supported algorithms: `sha256`, `pgp-detached`, `x509-pkcs7`.
- Provenance header on every report (FR-36): `(SIGNED by: <signer> · <date>)` for signed rulesets, `(UNREVIEWED — internal panel authored, no external legal review)` for the default
- `docs/ruleset-authoring.md` walks through the schema, the signing format, and a worked example using the dummy-signed `tests/fixtures/rulesets/acme-corp-signed-v1.0.json`

### Added — distribution surface (G6 mitigations)

- README first-section blockquote carries the verbatim UNREVIEWED disclosure (renders on PyPI's project page via `long_description`)
- New badge: `ruleset_legal_status: UNREVIEWED`, anchored to the in-README "Legal review status" section
- `litmus version` output adds `ruleset_legal_status: …` and `ruleset_signer: …` lines so the legal status surfaces at the command line, not just in reports
- Pre-drafted GitHub release-note body at `docs/release-notes-v1.0.0.md` — used by the release-on-tag workflow
- Release-note title format: `v1.0.0 — Article 5 screener (UNREVIEWED ruleset, internal panel authored)`

### Added — developer experience

- **GitHub Action wrapper** at `aiexponent/litmusai/.github/actions/litmusai-screen@v1` — drop-in CI integration with `path`, `fail-on`, `output-format`, and `override-file` inputs (FR-27) [The inputs are `path`, `fail-on`, `output-format`, `ruleset` and `python-version`; `override-file` never existed. Noted 2026-11-02.]
- **Conventional exit codes** (FR-28): 0 = clear / below-threshold, 1 = threshold exceeded, 2 = invalid input / schema error, 3 = tamper detected
- Three worked-example `system.yaml` files in `examples/` covering CLEAR (`example-clear.yaml`), AMBER (`example-amber.yaml`), and RED (`example-red.yaml`) verdicts. CI pin via `tests/integration/test_examples.py` ensures any future ruleset change that flips an example's verdict surfaces before release.

### Added — quality gates

- **257 tests passing** under `pytest --disable-socket` (NFR-8 zero-network gate)
- **87.39% coverage** across engine + models (PRD target: ≥ 80%)
- **`mypy --strict`** clean across 26 source files
- **`ruff check`** + **`ruff format --check`** clean across 45 files
- **`licensecheck`** clean — all 22 production dependencies are Apache / MIT / BSD compatible
- CI matrix: Ubuntu / macOS / Windows × Python 3.11 / 3.12 / 3.13

### Notes

- **Distribution name vs brand name.** The product brand is **LitmusAI**. The PyPI distribution is **`litmus-screener`** because `litmus-ai` and `litmusai` were already taken on PyPI by an unrelated AI project ("Litmus AI" hallucination-detection SDK). Install command: `pip install litmus-screener`. The CLI entry point is still `litmus`, the Python module is still `litmusai`, the GitHub repo is still `aiexponent/litmusai`. Same pattern as `pip install torch` for PyTorch.
- **Legal-review status: UNREVIEWED.** External lawyer review is **not** a release blocker per the project's published acceptance criteria (PRD §NFR-10). The package ships with conservative-by-default verdicts, prominent `UNREVIEWED` disclaimers on every distribution surface, and a Bring-Your-Own-Ruleset mechanism so customers with their own counsel can supply a signed ruleset today. A future `ruleset-2024-1689-v1.1` release will bump the ruleset's `legal_status` to `REVIEWED`; the LitmusAI package version (`1.0.x`) tracks API stability and will not bump for that change.
- **Not legal advice. Not a notified body.** Apache 2.0. AS IS.
