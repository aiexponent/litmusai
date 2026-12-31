# LitmusAI Screen: GitHub Action

Screen an AI system against Article 5 of the EU AI Act as a CI/CD gate.

## Usage

```yaml
- uses: actions/checkout@v7
  with:
    persist-credentials: false
- uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
  with:
    path: system.yaml
    fail-on: amber  # or: red, none
```

Pin `@v1.3.0`, a full version tag, or a commit SHA. There is no moving `v1` tag.

The Action installs `litmus-screener==1.3.0` from PyPI, the version of the Action
itself, and prints `litmus --version` to the log.

The Action at tags up to v1.2.1 installs the latest release from PyPI. On a GitHub-hosted runner, a workflow pinned to one of those tags gets 1.3.0 behaviour, exit code 4 included, as soon as 1.3.0 is on PyPI. Those tags have no screening-status output.

## Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `path` | Yes | (none) | Path to system.yaml |
| `fail-on` | No | `red` | `red`, `amber` or `none`, in any letter case |
| `output-format` | No | `json` | `json` or `sarif` |
| `ruleset` | No | (none: see below) | Path to a custom ruleset |
| `python-version` | No | `3.11` | Python version |
| `package` | No | `litmus-screener==1.3.0` | What pip installs. For LitmusAI's own tests. Leave unset. |

Without `ruleset`, the screen uses a ruleset saved on the runner with
`litmus use-ruleset` if there is one, and the bundled ruleset if not.
On a self-hosted runner that keeps files between jobs, pass `ruleset`, or add a step that fails unless the `ruleset-source` output is `bundled`.

## Outputs

| Output | Description |
|--------|-------------|
| `verdict` | Read together with screening-status. "clear" alone is not a pass. Values: `clear`, `amber`, `red` |
| `screening-status` | `complete`, `incomplete` or `preview`. `not_recorded` if the report has no status |
| `exit-code` | The exit code the screening step ended with |
| `report-path` | Path to the report file, JSON or SARIF |
| `ruleset-source` | `explicit`, `saved` or `bundled` |

If the screen did not run, only `exit-code` is set.

## When the step fails

Under `fail-on: red` and `fail-on: amber` the step fails unless the screening
status is exactly `complete`, and when the verdict meets the threshold.

When the verdict meets the threshold, the log says so before anything about
the status:

```text
::error::LitmusAI: the verdict is "red" and meets the fail-on threshold. Get legal review before deployment.
```

Under `fail-on: none` an incomplete screen does not fail the step. The Action
writes a warning to the run, and `screening-status` says `incomplete`.

The step also fails when the screen cannot run or writes no report, whatever
`fail-on` says.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | No threshold was met. From a file under --fail-on red or amber, the screen is also complete. Under --describe or --fail-on none, exit 0 says nothing about completeness. This is not approval or legal clearance. |
| 1 | The verdict met the --fail-on threshold. Get legal review before deployment. |
| 2 | The command could not run as asked: bad input, option, ruleset or file, or a file in a batch failed. There is no result to rely on. |
| 3 | `litmus verify`: the declared input does not match the hash in the report. |
| 4 | The screen is incomplete: required answers are missing, or the ruleset has no rules for some points. No threshold was met. This is not a pass. |

Exit 0 is weaker in four cases. `--fail-on none` exits 0 whatever the verdict or status. `--describe` can exit 0, but it is only a preview. The default `--fail-on red` exits 0 on AMBER, which still needs legal review and may rest on a `not_sure` answer; use `--fail-on amber` to stop on it. With a custom ruleset, "complete" means that every point has a rule, not that the rule is good. Gate on `summary.screening_status` being `complete` as well as the exit code.

A fact left out of the file counts as a missing answer. A required answer is one of three things: your own text in `name`, `purpose` and `system_description`, a value in the file for every fact under `inputs`, `outputs`, `deployment_context` and `generative_media`, and an answer to each of the five `influence` questions.

The Action does not run `litmus verify` or `--describe`, so it ends with 0, 1,
2 or 4, or with the shell's own code if `litmus` could not start.

## Example: fail a pull request on amber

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

## Example: upload SARIF to code scanning

The job needs `security-events: write`. On private repositories, code scanning
needs a GitHub Code Security licence; see GitHub's page
[About code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning).
We ran the Action with a pre-release build of 1.3.0 on a pull request in a public repository: a red point
showed as an error annotation, and an amber point and an incomplete screening
status as warning annotations, each on its line of the declaration.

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

No alert means no rule gave red or amber on the declared facts. It is not legal clearance.

Not legal advice. Not a notified body.
