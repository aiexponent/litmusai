# LitmusAI 1.3.0

From a declaration file under `--fail-on red` or `amber`, exit code `0` now means a complete screen that did not meet the threshold. Reference ruleset `ruleset-2024-1689-v1.2`, unchanged (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS. Not legal advice. Not a notified body.

Released on 31 December 2026.

**If you use the GitHub Action and change nothing, this release still reaches you.** Every released Action tag before v1.3.0, v1.0.0 to v1.2.1, installs the latest `litmus-screener`. On a fresh runner, a workflow pinned to one of those tags runs 1.3.0 from the moment it is on PyPI, exit code 4 for an incomplete screen included. A job that passed with an incomplete declaration now fails under `fail-on: red` or `amber`. A runner that already has an older version installed keeps it. Pin the Action to `@v1.3.0` and complete the declaration; [Migration](#migration) says how.

This release has breaking changes. If LitmusAI gates a deployment for you, read [Migration](#migration) before you upgrade.

## Why

An independent review of the published 1.2.1 package found ways a screen could exit `0` when it should not, and output that said more than the tool had checked. The starter file from `litmus init` passed untouched. A typing error in `--fail-on` switched the gate off. A ruleset saved with `litmus use-ruleset` was not used. A rule that could not be evaluated was skipped without a word. Reports said "signature verified" for a signature nobody had checked.

1.3.0 fixes these, with one exception that it only labels: the quick screen (`--describe`) infers exactly what it did before. It is now called a preview.

Verdicts did not change on our test cases. We screened the 175 declarations in `verification/` with 1.2.1 and with 1.3.0: verdict, confidence, fired rules and input hash are the same in 175 of 175.

## Affected versions

All eight releases on PyPI before this one: 1.0.0, 1.0.1, 1.1.0, 1.1.1, 1.1.2, 1.1.3, 1.2.0 and 1.2.1. They stay on PyPI and are not yanked.

- Reproduced on each of the eight published packages: the untouched starter exits `0`; an unknown or uppercase `--fail-on` value exits `0` on a RED verdict; `litmus use-ruleset` does not change what `litmus screen` uses; the quick screen misses systems described in words outside its keyword list.
- Reproduced on each of the eight: a fact that is left out of the file is read as `false` without a word.
- Reproduced on 1.0.0, 1.1.3 and 1.2.1: a file passed together with `--describe` is ignored; a rule with a broken expression is skipped, and `litmus verify-ruleset` accepts the ruleset.
- Reproduced on each of the eight with typer 0.12.5 and click 8.3.0: no screen runs. `litmus screen` prints the version and exits `0`, whatever the file says. A default install gets a newer typer and is not affected.
- Reproduced on each of the eight with typer 0.12.5 and with typer 0.25.1: when the variable `_LITMUS_COMPLETE` is `source_bash`, `litmus screen` prints shell completion text and exits `0` without screening. A default install gets a newer typer and exits `1`, also without screening.
- The "signature verified" wording is in the source of all eight.
- The `influence` and `scope` questions exist only in 1.2.0 and 1.2.1.

If you gated a deployment with one of these versions, screen the same declaration again with 1.3.0.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | No threshold was met. From a file under --fail-on red or amber, the screen is also complete. Under --describe or --fail-on none, exit 0 says nothing about completeness. This is not approval or legal clearance. |
| 1 | The verdict met the --fail-on threshold. Get legal review before deployment. |
| 2 | The command could not run as asked: bad input, option, ruleset or file, or a file in a batch failed. There is no result to rely on. |
| 3 | `litmus verify`: the declared input does not match the hash in the report. |
| 4 | The screen is incomplete: required answers are missing, or the ruleset has no rules for some points. No threshold was met. This is not a pass. |

Exit 0 is weaker in four cases. `--fail-on none` exits 0 whatever the verdict or status. `--describe` can exit 0, but it is only a preview. The default `--fail-on red` exits 0 on AMBER, which still needs legal review and may rest on a `not_sure` answer; use `--fail-on amber` to stop on it. With a custom ruleset, "complete" means that every point has a rule, not that the rule is good. Gate on `summary.screening_status` being `complete` as well as the exit code.

A required answer is one of three things: your own text in `name`, `purpose` and `system_description`, a value in the file for every fact under `inputs`, `outputs`, `deployment_context` and `generative_media`, and an answer to each of the five `influence` questions.

Code `4` is new. When more than one code applies, `2` comes before `1`, and `1` before `4`: an incomplete screen whose verdict meets the threshold exits `1`, and its report still says incomplete.

## What changed, by finding

L01 to L13 are the review's ids. L14 to L18 are ids we added. L13, a user study and an accuracy test on cases labelled by counsel, is not part of this release.

- **L01. `--fail-on` is checked.** It takes `red`, `amber` or `none`, in any letter case. Anything else exits `2`. In 1.2.1, `--fail-on redd` and `--fail-on RED` both exited `0` on a RED verdict.
- **L02. `litmus screen` takes exactly one input.** A file together with `--describe`, neither of them, or a blank description exits `2`. In 1.2.1 the file was ignored when both were given.
- **L03. A rule that cannot be evaluated is an error.** Every rule expression is parsed and tried when a ruleset loads. `verify-ruleset`, `use-ruleset`, `ruleset-info`, `diff-ruleset` and `--ruleset` refuse a broken ruleset with exit `2` and name the rule. In 1.2.1 the rule was skipped and its point could come back clear.
- **L04. Every report says whether the screen is complete.** Report version 1.3 adds `summary.screening_status` (`complete`, `incomplete` or `preview`) and `open_questions`. The terminal prints the status above the table. An incomplete screen exits `4` under `--fail-on red` and `--fail-on amber`. A clear point in an incomplete run reads `CLEAR (incomplete)`, never a bare `CLEAR`.
- **L05 and L15. `litmus use-ruleset` takes effect.** `screen`, `portfolio`, `ruleset-info` and `--version` pick the ruleset in one order: the `--ruleset` path, then the saved selection, then the bundled ruleset. Every run prints the ruleset and where it came from. `litmus use-ruleset --reset` removes the saved selection. A saved file that is missing or not valid exits `2`.
- **L06. The quick screen is labelled a preview.** The terminal says `PREVIEW`, lists the facts it inferred from the text, and states that it matches English keywords and does not understand a denial. The report has `screening_status` "preview". What it infers and its exit codes have not changed.
- **L07. `litmus portfolio` accounts for every file.** It exits `2` when any file cannot be screened; it used to exit `0` and leave the file out. The table has a Status column and totals. The JSON output is a versioned object.
- **L08. SARIF results have a file and a line.** Only amber and red points are results. A screen that is not complete adds one warning. We uploaded a file from the candidate build on a pull request in a public repository: a red point showed as an error annotation, and an amber point and an incomplete status as warning annotations, each on its line of the declaration.
- **L09. The GitHub Action installs its own release.** At `v1.3.0` it installs `litmus-screener==1.3.0`, prints `litmus --version`, and fails when no report is written. Under `fail-on: red` and `amber` it fails unless the screening status is `complete`. New outputs: `screening-status`, `exit-code`, `ruleset-source`. A `ruleset` path with spaces works. The release workflow now checks the tag against the package version and `main`.
- **L10. `litmus export` checks its input.** The file must be a report of version 1.0 to 1.3. Anything else exits `2` and writes nothing. `verify` and `debug` make the same check.
- **L11. The Markdown export shows the evidence.** Status, verdict and ruleset source are at the top. Each amber or red point has a section with its rationale, rules, citations, declared facts, open questions and next steps.
- **L12. Errors are one line.** A failure says what is wrong and how to fix it, and exits `2`. `litmus --debug <command>` adds the Python traceback.
- **L14. A signature block is reported as declared.** Versions 1.0.0 to 1.2.1 printed "signature verified", status "verified" and "ruleset_legal_status: REVIEWED" for any custom ruleset with a filled-in signature block. No signature, signer or review was checked. 1.3.0 says "review declared, identity unverified". If you shared a report made with such a ruleset, tell the people who received it.
- **L16. A file that can hide an answer is refused.** A declaration that repeats a key or uses a YAML merge key (<<) is refused with exit 2, because either can hide an answer. The same goes for anchors, aliases and a few other YAML forms listed under Migration, and for a ruleset that repeats a JSON key.
- **L17. An old typer beside a new click no longer switches the screen off.** With typer 0.12 and click 8.3 or later, no screen ran and the exit code was `0`. 1.3.0 needs typer 0.18.0 or newer. We ran a red, a clear, an incomplete and a missing file, and a mistyped `--fail-on`, with every typer release from 0.18.0 to 0.35.0 and every click release from 8.1.0 to 8.5.1 that can be installed together, on Python 3.13. The exit code was right each time. If an older typer is installed all the same, every command stops with an error.
- **L18. A shell completion variable no longer skips the screen.** With typer 0.25 or older and a variable such as `_LITMUS_COMPLETE` set to a completion value, every command printed completion text and exited `0`. 1.3.0 has no shell completion: it ignores the variable, runs the command and gives the usual exit code.

Also in this release:

- **A fact that is not in the file makes the screen incomplete.** Every field under `inputs`, `outputs`, `deployment_context` and `generative_media` needs a value in the file. The status block names a missing one as `<field>: not in the file`, or `<block>: not in the file (all <n> facts)` for a whole block, and the run exits `4`. The screen still reads the fact as `false`, and says so. A clear point that rests on a missing fact has confidence `low`. Releases 1.0.0 to 1.2.1 read a missing fact as `false` in silence, so deleting the line that made a system red gave CLEAR and exit `0`.
- The Markdown export lists a fact under "Declared facts" only when the file states it. A default is never listed.
- A screen is incomplete when the ruleset has no rules for one of the ten points. The point shows `NOT SCREENED`.
- A custom ruleset without a signature block is labelled "custom ruleset, no signature block". 1.2.1 said the AiExponent panel had authored it.
- The rationale of a clear point says "on the declared facts". The penalty text names the lower limit for SMEs (Art. 99(6)).
- Files are read and written as UTF-8 on every platform.
- `litmus verify` reports a difference as `MISMATCH`. It said `TAMPERED`, which was wrong for an honest edit or for the wrong file. The exit code is still `3`.
- A rule that compares an `influence` or `scope` answer with `true` or `false` is refused when the ruleset loads. Those answers are text.
- A declaration larger than 1 MB is refused, and so is a ruleset or report larger than 10 MB.
- A declaration with a character that changes the order text is shown in (U+202A to U+202E, U+2066 to U+2069) is refused, because such a character can hide an answer.
- A name, purpose or description made only of characters that show nothing counts as blank.
- When the verdict meets the threshold, the GitHub Action says so in the log before anything about the screening status.
- `litmus diff-ruleset --help` gives the exit codes: `0` the rulesets are the same, `1` they differ, `2` error.
- The `litmus init` template explains more of its fields, the two emotion fields among them.

`CHANGELOG.md` has the full list.

## Migration

Each item says which runs start to fail, why, and what to do.

### Runs that now exit 4

**A declaration that leaves out a fact.** A declaration that leaves out a fact makes the screen incomplete. Every true or false fact under inputs, outputs, deployment_context and generative_media must be in the file. Releases 1.0.0 to 1.2.1 read a missing fact as false and did not say so. A file written before 1.1.0 lacks generative_media, inputs.social_behaviour_data and outputs.detrimental_treatment_unrelated_context. Add the lines below and set each one to what is true. Do not paste them unread: every false is an answer you give.

Under `inputs:`, add:

```yaml
  social_behaviour_data: false        # conduct outside the service: social media, associations
```

Under `outputs:`, add:

```yaml
  detrimental_treatment_unrelated_context: false   # score used against the person elsewhere
```

At the top level, add:

```yaml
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
```

The `other` line of `inputs`, `outputs` and `deployment_context` counts too. Every `litmus init` template wrote it. If one of yours lacks it, add `other: null` to that block, or the text that belongs there.

The status block names what is missing, so you can also screen the file once and add what it lists:

```text
Screening status: INCOMPLETE. This is not a pass.
  The verdict below rests on partial answers. Still needed:
    inputs.social_behaviour_data: not in the file
    outputs.detrimental_treatment_unrelated_context: not in the file
    generative_media: not in the file (all 11 facts)
  A fact that is not in the file was read as false for this screen.
  Fill these in, then screen again.
```

None of our 175 test declarations leaves out a fact, so this rule moves none of the figures below.

**Any blank `influence` answer.** Any unanswered influence question now makes the screen incomplete, whatever ruleset you use. It exits 4 under --fail-on red or amber, or 1 if the threshold is met. Answer all five questions. If you do not know, answer "not_sure", not "no". Expect this to affect most existing files: 172 of our own 175 test declarations are now incomplete, and 112 of them move from exit 0 to exit 4 under the default --fail-on red.

Under `--fail-on amber`, 60 of the 175 move from exit `0` to exit `4`. We measured both figures by screening `verification/declarations/` with 1.2.1 and with the 1.3.0 build. Verdicts are unchanged in 175 of 175.

"Unanswered" means the value `not_answered`, or a question missing from the file. A question with nothing after the colon is bad input and exits `2`, as it did in 1.2.1.

A file written before 1.2.0 has no `influence` block. Add this one at the top level and answer each question:

```yaml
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
```

A missing `scope` block does not make the screen incomplete. `litmus init --output new.yaml` writes a full starter if you want to copy that block too.

Do not answer `no` to make the gate pass. A `no` you cannot stand behind is worse than a blank. `--fail-on none` is no fix either: it switches the gate off.

**Finding the affected files.** `litmus portfolio <folder>` screens every declaration in a folder and shows `COMPLETE` or `INCOMPLETE` for each in its Status column. A shell loop does the same from a script. It prints the status of each file, or `error` when the file cannot be screened:

```bash
for f in systems/*.yaml; do
  if litmus screen "$f" --fail-on none --output check.json --quiet 2>/dev/null; then
    python3 -c 'import json,sys; print(json.load(open("check.json"))["summary"]["screening_status"], sys.argv[1])' "$f"
  else
    echo "error $f"
  fi
done
```

```text
error systems/broken.yaml
complete systems/invoice.yaml
incomplete systems/old.yaml
```

`--fail-on none` is right here because the loop reads the status and gates nothing. Run `litmus screen` on a file by itself to see what it still needs.

**A blank or untouched declaration.** A blank or untouched name, purpose or system_description makes the screen incomplete. "Untouched" is the text `litmus init` writes. "Blank" is a value of spaces only, or of characters that show nothing. An empty value (`""`) exits `2`, as before.

**A ruleset with no rules for a point.** If your ruleset has no rule for one or more of the ten Article 5 points, every screen with it is incomplete and those points show `NOT SCREENED`. Add at least one rule for each point. A ruleset written before points (ba) and (bb) existed is the likely case.

### Runs that now exit 1

**`--fail-on` in upper case.** Upper case is accepted now, so `--fail-on RED` gates as you meant it to: a run that exited `0` on a RED verdict exits `1`. An incomplete screen whose verdict meets the threshold exits `1` too, not `4`.

### Runs that now exit 2

**A command line without a command.** With typer 0.18 to 0.23 and click 8.1, `litmus ./system.yaml` or `litmus` alone printed the help and exited `0`. Write `litmus screen ./system.yaml`.

**A typing error or unsupported value in `--fail-on`.** `redd`, `high` and the like exited `0` in 1.2.1. Use `red`, `amber` or `none`, in any letter case.

**A path together with `--describe`.** Pass one or the other. A script that passed both was screening the text and ignoring the file.

**A ruleset with a broken rule.** Run `litmus verify-ruleset <file>`. The error names each rule that cannot be evaluated. Fix the expression. Until 1.3.0 that rule never fired, so expect verdicts to change once it does.

**A ruleset that repeats a JSON key.** Keep one of the two. 1.2.1 used the last one.

**A custom rule that compares an `influence` or `scope` answer with `true` or `false`.** Those answers are text: `"yes"`, `"no"`, `"not_sure"` or `"not_answered"`. A rule such as `system.influence.subliminal_techniques == true` loaded in 1.2.1 and never fired; with `!=` it always fired. 1.3.0 refuses the ruleset and names the rule. Compare with text, `== "yes"` or `!= "no"`, and expect verdicts to change once the rule works as written.

**A declaration that repeats a key, or uses a merge key, an anchor or an alias.** Write the fields out in full, and keep the value that is true. Put quotes around text that starts with `&` or `*`. The other refused forms are:

- a key that is a block or a list;
- a value that runs over lines not indented further than its key;
- a value inside braces that does not start and end on the line of its key;
- a line break other than LF or CRLF;
- a `!!binary` value, a `!!null` tag on text, or a type tag on a block or a list.

The error names the line. YAML that a program writes in brace style on several lines is often refused; block style, the default of PyYAML, is not.

**A declaration larger than 1 MB, or a ruleset or report larger than 10 MB.** Check that it is the right file.

**A declaration with a character that changes the order text is shown in.** These are U+202A to U+202E and U+2066 to U+2069. The error names the line. Remove the character. The plain direction marks that Hebrew and Arabic text can need (U+200E, U+200F, U+061C) are accepted.

**A saved ruleset whose file is gone or no longer valid.** Restore the file or run `litmus use-ruleset --reset`.

**A portfolio folder with a file that cannot be screened.** `litmus portfolio` exits `2`, where it exited `0`. This includes a YAML file that is not a declaration, such as a `docker-compose.yml`, and a link whose target is gone. Keep declarations in a folder of their own.

**Failures that used to exit 1 with a traceback.** A missing output folder or an invalid ruleset printed a Python traceback and exited `1`, the code for "threshold met". They now print one line and exit `2`. If a script treats `1` as "verdict met the threshold", it was also catching these.

**A file that is not a report, passed to `export`, `verify` or `debug`.** Nothing is written. Reports without a `report_version` are no longer accepted; every released version wrote one.

### A saved ruleset selection now takes effect

If you ever ran `litmus use-ruleset` with 1.2.1 or earlier, the selection is still saved, and until now only `litmus --version` read it. After the upgrade, `screen` and `portfolio` use that ruleset. Run `litmus --version` and read the `ruleset_source` line. `litmus use-ruleset --reset` goes back to the bundled ruleset.

### Portfolio output (breaking)

`litmus portfolio --output` writes an object, no longer an array:

```json
{
  "portfolio_version": "1.0",
  "litmusai_version": "1.3.0",
  "generated_at": "...",
  "ruleset": { },
  "counts": { "total": 3, "screened": 2, "errors": 1, "red": 1, "amber": 0, "clear": 1, "complete": 2, "incomplete": 0 },
  "files": [
    { "path": "clear.yaml", "status": "screened", "report": { } },
    { "path": "docker-compose.yml", "status": "error", "error": { "message": "...", "fix": "...", "details": [] } }
  ]
}
```

Read `.files[].report` where you read `.[]`. The block above shows the shape; `{ }` and `"..."` stand for content left out. The schema is in the package as `portfolio-report.schema.json`. `litmus portfolio` is a report, not a gate. It exits 0 when every file was processed, whatever the verdicts, so read each file's status and verdict.

### SARIF

- Only amber and red points are results. 1.2.1 wrote ten results for every screen, clear points included as level `note`, none with a location.
- Every result of a declaration screened with 1.3.0 has a file and a line. A preview, or a report from before 1.3, has no location unless you pass `--source-path`.
- The verdict of every point, clear ones included, is in the run property `category_verdicts`, next to `screening_status` and `not_screened`.
- A screen that is not complete, a preview, and a report from before 1.3 get one warning result, `litmusai/screening-status`.

A script that counts SARIF results, or looks for `note` results, needs a change. No alert means no rule gave red or amber on the declared facts. It is not legal clearance.

### Wording you may match on

| 1.2.1 | 1.3.0 |
|---|---|
| `signature_status: "verified"` in a report | `"declared"` |
| `(SIGNED by: <signer> · <date> · signature verified)` | `(review declared, identity unverified; declared signer: <signer>, <date>)` |
| `ruleset_legal_status: REVIEWED` | `ruleset_legal_status: REVIEW DECLARED` |
| `diff-ruleset`: `signed` | `declared` |
| `Overall verdict: CLEAR` on an incomplete screen | `Overall verdict: CLEAR on partial answers (not a pass)` |
| `TAMPERED: input hash does not match.` | `MISMATCH: the declared input does not match the hash in the report.` |

Reports written by 1.0.0 to 1.2.1 still load. Their status reads "not recorded", and Markdown and SARIF exports of them carry the new label. Read a 1.3 report with 1.3.0. Version 1.2.1 opens one, but shows CLEAR without the screening status.

The Markdown export has a new layout. The terminal prints the status block before the table, and the ruleset source on every run. With `--quiet`, the ruleset line goes to stderr, and so does the status when it is not complete.

### GitHub Action

Every released Action tag up to v1.2.1 installs the latest `litmus-screener` from PyPI. On a GitHub-hosted runner, a workflow pinned to one of those tags gets 1.3.0 behaviour, exit code 4 included, as soon as 1.3.0 is on PyPI. Those tags have no screening-status output.

Pin `@v1.3.0`:

```yaml
- uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
  with:
    path: system.yaml
    fail-on: amber
```

There is no moving `v1` tag. At `v1.3.0` the Action installs `litmus-screener==1.3.0`, and under `fail-on: red` and `amber` it fails unless the screening status is `complete`. Under `fail-on: none` it passes with a warning. An `output-format` other than `json` or `sarif` now fails the step; any other value used to mean `json`. Read the `verdict` output together with `screening-status`: "clear" alone is not a pass.

When the verdict meets the threshold, the log now says so before anything about the status:

```text
::error::LitmusAI: the verdict is "red" and meets the fail-on threshold. Get legal review before deployment.
```

On a self-hosted runner that keeps files between jobs, pass `ruleset`, or add a step that fails unless the `ruleset-source` output is `bundled`. Without `ruleset`, the Action uses a ruleset saved on the runner with `litmus use-ruleset` if there is one.

### Packaging

The lowest supported typer version is 0.18.0 (was 0.12). Installing 1.3.0 upgrades an older typer.

If a requirements or constraints file pins typer below 0.18.0, raise or remove the pin. With the pin, `pip install litmus-screener==1.3.0` reports a conflict, and without `==1.3.0` pip can install 1.2.1 instead, which has fault L17. Check with `pip show litmus-screener`: the version must be 1.3.0.

If something else installs an older typer later, pip prints an error and installs it all the same. Every `litmus` command then stops with an error and exit code `2`. With typer 0.12.3 or older the error is a Python traceback and the code is `1`, which is not a verdict.

## Known limits

- **The quick screen is no more accurate than before.** On the 51 test cases that should be red, it missed 27 on the point being tested, and in 22 of those 27 the overall verdict was clear too. 1.3.0 gives the same quick-screen verdict as 1.2.1 on all 175 cases. Do not use it as a gate.
- **`not_sure` counts as an answer.** A screen with `not_sure` answers can be complete, and an AMBER that rests on one exits `0` under the default `--fail-on red`.
- **A rule that never fires counts as covering its point.** LitmusAI checks that a ruleset has at least one rule for each Article 5 point. It does not check whether the rules are good. A rule that can never give red or amber still counts.
- **Text inside a text field is not parsed.** `other: "dashboard, emotion_inferences: true"` is a note, and so is block text after `|` or `>`. Only the fields themselves are screened.
- **Signatures are not cryptographically checked.** "Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset.
- **Every answer is self-declared.** `COMPLETE` means the required answers are present. LitmusAI did not check that they are true.
- **Point (f) reads one field.** Only `outputs.emotion_inferences` is screened for emotion inference. A file that sets `inputs.emotional_state_inference` and leaves `outputs.emotion_inferences` at `false` comes back clear on point (f). Set both if your system infers emotions.
- **`litmus verify` does not tell you the status of a file.** It compares the declared input with the hash in the report. A file with a fact line deleted can have the same hash as the full file, because a missing fact is read as `false`, and the status that `verify` prints is the one stored in the report. Screen the file again to know its status.
- **An edited report can carry a changed point label.** `litmus export` and `litmus debug` print the label that the report file holds for each point. `litmus verify` covers the declared input only, so it does not notice a label that someone changed in the file.
- **Accuracy outside the test cases has not been measured.** The 175 cases are worked examples from the Commission's guidelines (150) and from the recitals of Regulation (EU) 2026/1744 (25), not a sample of real systems. A user study is planned.

## Known issues

- **A custom rule that compares a true-or-false fact with text still loads, and does not work.** With `==`, as in `system.outputs.emotion_inferences == "yes"`, it never fires. With `!=` it always fires. `litmus verify-ruleset` accepts both. Compare facts with `true` or `false`.
- **Fourteen fact fields in the starter file have no comment yet.** They are `biometric`, `facial_images`, `scraped_internet_data`, `individual_scores`, `behaviour_predictions`, `criminal_risk_predictions`, `sensitive_attribute_classifications`, `freetext_generations`, `workplace`, `education`, `public_space`, `real_time_operation`, `law_enforcement_use` and `healthcare`.

## Upgrade

```bash
pip install --upgrade litmus-screener==1.3.0
litmus --version
```

Requires Python 3.11 or newer. Installing needs a package index; screening makes no network calls. Full details in `CHANGELOG.md`.
