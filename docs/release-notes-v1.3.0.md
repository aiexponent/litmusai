# LitmusAI 1.3.0

Exit code `0` now means a complete screen that did not meet the threshold. Reference ruleset `ruleset-2024-1689-v1.2`, unchanged (UNREVIEWED: internal panel authored, no external lawyer review). Apache 2.0, AS IS. Not legal advice. Not a notified body.

This release has breaking changes. If LitmusAI gates a deployment for you, read [Migration](#migration) before you upgrade.

## Why

An independent review of the published 1.2.1 package found ways a screen could exit `0` when it should not, and output that said more than the tool had checked. The starter file from `litmus init` passed untouched. A typing error in `--fail-on` switched the gate off. A ruleset saved with `litmus use-ruleset` was not used. A rule that could not be evaluated was skipped without a word. Reports said "signature verified" for a signature nobody had checked.

1.3.0 fixes these, with one exception that it only labels: the quick screen (`--describe`) infers exactly what it did before. It is now called a preview.

Verdicts did not change. We screened the 175 declarations in `verification/` with 1.2.1 and with 1.3.0: verdict, confidence, fired rules and input hash are the same in 175 of 175.

## Affected versions

All eight releases on PyPI before this one: 1.0.0, 1.0.1, 1.1.0, 1.1.1, 1.1.2, 1.1.3, 1.2.0 and 1.2.1. They stay on PyPI and are not yanked.

- Reproduced on each of the eight published packages: the untouched starter exits `0`; an unknown or uppercase `--fail-on` value exits `0` on a RED verdict; `litmus use-ruleset` does not change what `litmus screen` uses; the quick screen misses systems described in words outside its keyword list.
- Reproduced on 1.0.0, 1.1.3 and 1.2.1: a file passed together with `--describe` is ignored; a rule with a broken expression is skipped, and `litmus verify-ruleset` accepts the ruleset.
- The "signature verified" wording is in the source of all eight.
- The `influence` and `scope` questions exist only in 1.2.0 and 1.2.1.

If you gated a deployment with one of these versions, screen the same declaration again with 1.3.0.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | The screen is complete and the verdict is below the --fail-on threshold. This is not approval or legal clearance. |
| 1 | The verdict met the --fail-on threshold. Get legal review before deployment. |
| 2 | The command could not run as asked: bad input, option, ruleset or file, or a file in a batch failed. There is no result to rely on. |
| 3 | `litmus verify`: the declared input does not match the hash in the report. |
| 4 | The screen is incomplete: required answers are missing, or the ruleset has no rules for some points. No threshold was met. This is not a pass. |

Exit 0 is weaker in three cases. `--fail-on none` exits 0 whatever the verdict or status. `--describe` can exit 0, but it is only a preview. The default `--fail-on red` exits 0 on AMBER, which still needs legal review and may rest on a `not_sure` answer; use `--fail-on amber` to stop on it. With a custom ruleset, "complete" means that every point has a rule, not that the rule is good. Gate on `summary.screening_status` being `complete` as well as the exit code.

Code `4` is new. When more than one code applies, `2` comes before `1`, and `1` before `4`: an incomplete screen whose verdict meets the threshold exits `1`, and its report still says incomplete.

## What changed, by finding

The ids are those of the review.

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

Also in this release:

- A screen is incomplete when the ruleset has no rules for one of the ten points. The point shows `NOT SCREENED`.
- A custom ruleset without a signature block is labelled "custom ruleset, no signature block". 1.2.1 said the AiExponent panel had authored it.
- The rationale of a clear point says "on the declared facts". The penalty text names the lower limit for SMEs (Art. 99(6)).
- Files are read and written as UTF-8 on every platform.

`CHANGELOG.md` has the full list.

## Migration

Each item says which runs start to fail, why, and what to do.

### Runs that now exit 4

**Any blank `influence` answer.** Any unanswered influence question now makes the screen incomplete, whatever ruleset you use. It exits 4 under --fail-on red or amber, or 1 if the threshold is met. Answer all five questions. If you do not know, answer "not_sure", not "no". Expect this to affect most existing files: 172 of our own 175 test declarations are now incomplete, and 112 of them move from exit 0 to exit 4 under the default --fail-on red.

Under `--fail-on amber`, 60 of the 175 move from exit `0` to exit `4`. We measured both figures by screening `verification/declarations/` with 1.2.1 and with the 1.3.0 build. Verdicts are unchanged in 175 of 175.

"Unanswered" means the value `not_answered`, or a question missing from the file. A question with nothing after the colon is bad input and exits `2`, as it did in 1.2.1.

Do not answer `no` to make the gate pass. A `no` you cannot stand behind is worse than a blank, and `--fail-on none` switches the gate off.

**A blank or untouched declaration.** A blank or untouched name, purpose or system_description makes the screen incomplete. "Untouched" is the text `litmus init` writes. "Blank" is a value of spaces only. An empty value (`""`) exits `2`, as before.

**A ruleset with no rules for a point.** If your ruleset has no rule for one or more of the ten Article 5 points, every screen with it is incomplete and those points show `NOT SCREENED`. Add at least one rule for each point. A ruleset written before points (ba) and (bb) existed is the likely case.

### Runs that now exit 2

**A typing error or unsupported value in `--fail-on`.** `redd`, `high` and the like exited `0` in 1.2.1. Use `red`, `amber` or `none`. Upper case is accepted now, so `--fail-on RED` gates as you meant it to: a run that exited `0` on a RED verdict exits `1`.

**A path together with `--describe`.** Pass one or the other. A script that passed both was screening the text and ignoring the file.

**A ruleset with a broken rule.** Run `litmus verify-ruleset <file>`. The error names each rule that cannot be evaluated. Fix the expression. Until 1.3.0 that rule never fired, so expect verdicts to change once it does.

**A ruleset that repeats a JSON key.** Keep one of the two. 1.2.1 used the last one.

**A declaration that repeats a key, or uses a merge key, an anchor or an alias.** Write the fields out in full, and keep the value that is true. Put quotes around text that starts with `&` or `*`. The other refused forms are:

- a key that is a block or a list;
- a value that runs over lines not indented further than its key;
- a value inside braces that does not start and end on the line of its key;
- a line break other than LF or CRLF;
- a `!!binary` value, a `!!null` tag on text, or a type tag on a block or a list.

The error names the line. YAML that a program writes in brace style on several lines is often refused; block style, the default of PyYAML, is not.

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
    { "path": "docker-compose.yml", "status": "error", "error": "..." }
  ]
}
```

Read `.files[].report` where you read `.[]`. The block above shows the shape; `{ }` and `"..."` stand for content left out. The schema is in the package as `portfolio-report.schema.json`. `litmus portfolio` is a report, not a gate. It exits 0 when every file was processed, whatever the verdicts, so read each file's status and verdict.

### SARIF

- Only amber and red points are results. 1.2.1 wrote ten results for every screen, clear points included as level `note`, none with a location.
- Every result has a file and a line.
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

Reports written by 1.0.0 to 1.2.1 still load. Their status reads "not recorded", and Markdown and SARIF exports of them carry the new label.

The Markdown export has a new layout. The terminal prints the status block before the table, and the ruleset source on every run. With `--quiet`, the ruleset line goes to stderr, and so does the status when it is not complete.

### GitHub Action

Every released Action tag up to v1.2.1 installs the latest `litmus-screener` from PyPI. A workflow pinned to one of those tags gets 1.3.0 behaviour, exit code `4` included, as soon as 1.3.0 is on PyPI, without a change on your side.

Pin `@v1.3.0`:

```yaml
- uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
  with:
    path: system.yaml
    fail-on: amber
```

There is no moving `v1` tag. At `v1.3.0` the Action installs `litmus-screener==1.3.0`, and under `fail-on: red` and `amber` it fails unless the screening status is `complete`. Under `fail-on: none` it passes with a warning. An `output-format` other than `json` or `sarif` now fails the step; any other value used to mean `json`. Read the `verdict` output together with `screening-status`: "clear" alone is not a pass.

### Packaging

The lowest supported typer version is 0.12.4 (was 0.12).

## Known limits

- **The quick screen is no more accurate than before.** On the 51 test cases that should be red, it missed 27 on the point being tested, and in 22 of those 27 the overall verdict was clear too. 1.3.0 gives the same quick-screen verdict as 1.2.1 on all 175 cases. Do not use it as a gate.
- **`not_sure` counts as an answer.** A screen with `not_sure` answers can be complete, and an AMBER that rests on one exits `0` under the default `--fail-on red`.
- **A rule that never fires counts as covering its point.** LitmusAI checks that a ruleset has at least one rule for each Article 5 point. It does not check whether the rules are good. A rule that can never give red or amber still counts.
- **Text inside a text field is not parsed.** `other: "dashboard, emotion_inferences: true"` is a note, and so is block text after `|` or `>`. Only the fields themselves are screened.
- **Signatures are not cryptographically checked.** "Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset.
- **Every answer is self-declared.** `COMPLETE` means the required answers are present. LitmusAI did not check that they are true.
- **Accuracy outside the test cases has not been measured.** The 175 cases are worked examples from the Commission's guidelines, not a sample of real systems. A user study is planned.

## Upgrade

```bash
pip install --upgrade litmus-screener==1.3.0
litmus --version
```

Requires Python 3.11 or newer. Installing needs a package index; screening makes no network calls. Full details in `CHANGELOG.md`.
