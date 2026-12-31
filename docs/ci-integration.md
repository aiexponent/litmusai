# CI/CD Integration

LitmusAI can stop a pipeline on a red or amber verdict, and on a screen that is not complete. Accept a result only when the screening status is `complete`.

## GitHub Action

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

This is the workflow in the README. It writes a JSON report and uploads nothing; the SARIF workflow is [further down](#sarif-for-github-code-scanning).

Pin `@v1.3.0`, a full version tag, or a commit SHA. There is no moving `v1` tag. The Action at `v1.3.0` installs `litmus-screener==1.3.0` and prints `litmus --version` to the log.

The Action at tags up to v1.2.1 installs the latest release from PyPI. On a GitHub-hosted runner, a workflow pinned to one of those tags gets 1.3.0 behaviour, exit code 4 included, as soon as 1.3.0 is on PyPI. Those tags have no screening-status output.

### Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `path` | Yes | (none) | Path to system.yaml |
| `fail-on` | No | `red` | `red`, `amber` or `none`, in any letter case |
| `output-format` | No | `json` | `json` or `sarif`. Any other value fails the step |
| `ruleset` | No | (none) | Path to a custom ruleset |
| `python-version` | No | `3.11` | Python version |
| `package` | No | `litmus-screener==1.3.0` | What pip installs. For LitmusAI's own tests. Leave unset. |

Without `ruleset`, the screen uses a ruleset saved on the runner with `litmus use-ruleset` if there is one, and the bundled ruleset if not. On a self-hosted runner that keeps files between jobs, pass `ruleset`, or add a step that fails unless the `ruleset-source` output is `bundled`.

### Outputs

| Output | Description |
|--------|-------------|
| `verdict` | Read together with screening-status. "clear" alone is not a pass. Values: `clear`, `amber`, `red` |
| `screening-status` | `complete`, `incomplete` or `preview`. `not_recorded` if the report has no status |
| `exit-code` | The exit code the screening step ended with |
| `report-path` | Path to the report file, JSON or SARIF |
| `ruleset-source` | `explicit`, `saved` or `bundled` |

If the screen did not run, only `exit-code` is set.

### When the step fails

- Under `fail-on: red` and `fail-on: amber`, the step fails when the verdict meets the threshold, and it fails unless the screening status is exactly `complete`.
- When the verdict meets the threshold, the log says so before anything about the status:

  ```text
  ::error::LitmusAI: the verdict is "red" and meets the fail-on threshold. Get legal review before deployment.
  ```

- Under `fail-on: none`, an incomplete screen does not fail the step. The Action writes a warning to the run and sets `screening-status` to `incomplete`. If a later step acts on the result, test both outputs (here the Action step has `id: litmus`):

  ```yaml
  - if: ${{ steps.litmus.outputs.screening-status == 'complete' && steps.litmus.outputs.verdict == 'clear' }}
    run: echo "complete screen, no rule gave red or amber"
  ```

- The step fails when the screen cannot run or writes no report, whatever `fail-on` says.

## CLI in any CI

```bash
pip install litmus-screener==1.3.0
litmus screen system.yaml --fail-on amber --output report.json --quiet
```

**Pin the dependencies too.** LitmusAI 1.3.0 accepts later releases of typer and click that nobody has tested with it. With earlier versions, one such pair made `litmus screen` exit `0` without screening. For a gate, record the versions you tested with `pip freeze > constraints.txt`, and install with `pip install litmus-screener==1.3.0 -c constraints.txt`. The GitHub Action pins `litmus-screener` but not its dependencies. It fails when no report is written.

With `--quiet`, nothing goes to standard output. The ruleset goes to stderr, and so does the status when it is not complete:

```text
Ruleset: ruleset-2024-1689-v1.2 (bundled with litmus-screener 1.3.0)
Screening status: INCOMPLETE. This is not a pass. Needed: outputs.emotion_inferences, influence.significant_harm_likely.
```

`--quiet` does not print the verdict. The exit code and `summary.overall_verdict` in the report carry it. With `--fail-on red`, an AMBER verdict exits `0` and `--quiet` prints nothing about it, so the job is green and the log is silent. Use `--fail-on amber`, or read `summary.overall_verdict` from the report.

A pipe hides the exit code unless the shell uses `set -o pipefail`. `litmus screen system.yaml --fail-on amber | tee screen.log` ends with the status of `tee`, which is `0`, so a red verdict does not stop the step. The safe form:

```bash
set -o pipefail
litmus screen system.yaml --fail-on amber --output report.json | tee screen.log
```

The report is written on exit codes `0`, `1` and `4`. On exit code `2` no report is written, and the error says so.

To accept only a complete screen in a script, read the status from the report as well as the exit code:

Remove the old report first. If a run ends without a screen, there is then no report to read, and the second command fails.

```bash
rm -f report.json
litmus screen system.yaml --fail-on amber --output report.json --quiet || exit $?
python3 -c 'import json,sys; sys.exit(0 if json.load(open("report.json"))["summary"]["screening_status"] == "complete" else 4)'
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | No threshold was met. From a file under --fail-on red or amber, the screen is also complete. Under --describe or --fail-on none, exit 0 says nothing about completeness. This is not approval or legal clearance. |
| 1 | The verdict met the --fail-on threshold. Get legal review before deployment. |
| 2 | The command could not run as asked: bad input, option, ruleset or file, or a file in a batch failed. There is no result to rely on. |
| 3 | `litmus verify`: the declared input does not match the hash in the report. |
| 4 | The screen is incomplete: required answers are missing, or the ruleset has no rules for some points. No threshold was met. This is not a pass. |

Exit 0 is weaker in four cases. `--fail-on none` exits 0 whatever the verdict or status. `--describe` can exit 0, but it is only a preview. The default `--fail-on red` exits 0 on AMBER, which still needs legal review and may rest on a `not_sure` answer; use `--fail-on amber` to stop on it. With a custom ruleset, "complete" means that every point has a rule, not that the rule is good. Gate on `summary.screening_status` being `complete` as well as the exit code.

A fact left out of the file counts as a missing answer. A required answer is one of three things: your own text in `name`, `purpose` and `system_description`, a value in the file for every fact under `inputs`, `outputs`, `deployment_context` and `generative_media`, and an answer to each of the five `influence` questions.

When more than one code applies, `2` comes before `1`, and `1` before `4`. An incomplete screen whose verdict meets the threshold exits `1`, and its report still says incomplete.

Two inputs that look alike end differently. An `influence` question with the value `not_answered` makes the screen incomplete: exit `4`. A question with no value at all after the colon is bad input: exit `2`.

## SARIF for GitHub Code Scanning

```bash
litmus screen system.yaml --output report.json
litmus export report.json --output report.sarif --format sarif
```

Inside a git checkout, the SARIF file names the declaration by its path from the root of the repository, wherever you run the commands.

What the file holds:

- One result for each amber or red point. Red is level `error`, amber is `warning`. Each result names the declaration and the line of the answer behind it.
- One `warning` result, `litmusai/screening-status`, when the screen is not complete. It names what is missing.
- No result for a clear point. The verdict of every point is in the run property `category_verdicts`, next to `screening_status` and `not_screened`.

No alert means no rule gave red or amber on the declared facts. It is not legal clearance.

A preview, and a report written before 1.3, record no declaration path. `litmus export` then prints a warning and writes results without a location. Pass `--source-path <declaration>` to give one.

With the Action, set `output-format: sarif` and upload the file. The job needs `security-events: write`:

```yaml
# .github/workflows/article5.yml
name: Article 5 Screening
on: [pull_request]
permissions:
  contents: read
  security-events: write

jobs:
  screen:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - id: litmus
        uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
        with:
          path: system.yaml
          fail-on: amber
          output-format: sarif
      - if: ${{ !cancelled() && steps.litmus.outputs.report-path != '' }}
        uses: github/codeql-action/upload-sarif@v4
        with:
          sarif_file: ${{ steps.litmus.outputs.report-path }}
```

We ran the Action with a pre-release build of 1.3.0 on a pull request in a public repository. In the Files changed view, a red point showed as an error annotation, and an amber point and an incomplete screening status as warning annotations, each on its line of the declaration.

On private repositories, code scanning needs a GitHub Code Security licence; see GitHub's page [About code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning).

## Portfolio Screening

```bash
litmus portfolio ./systems/ --output portfolio-report.json
```

Screens every `.yaml` and `.yml` file in a folder. Subfolders are not scanned.

`litmus portfolio` is a report, not a gate. It exits 0 when every file was processed, whatever the verdicts, so read each file's status and verdict. It has no `--fail-on` option. The Status column of its table shows which files are incomplete.

It exits `2` when any file cannot be screened. That includes a YAML file in the folder that is not a declaration, such as a `docker-compose.yml`, so keep declarations in a folder of their own.

`--output` writes one JSON object: `portfolio_version`, `litmusai_version`, `generated_at`, the `ruleset` used, `counts`, and `files`. Each entry in `files` has a `path`, a `status` of `screened` or `error`, and the `report` or the `error`. `counts.clear` counts every file whose verdict is clear, incomplete ones included, so do not gate on `counts` alone. Read `report.summary.screening_status` of each file. To gate on a portfolio, read it:

```bash
jq -e '.counts.errors == 0 and ([.files[].report.summary | select(.screening_status != "complete" or .overall_verdict != "clear")] | length == 0)' portfolio-report.json
```

---

*Not legal advice. Not a notified body.*
