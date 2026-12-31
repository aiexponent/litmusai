# LitmusAI Screen: GitHub Action

Screen an AI system against Article 5 of the EU AI Act as a CI/CD gate.

## Usage

```yaml
- uses: actions/checkout@v7
- uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
  with:
    path: system.yaml
    fail-on: amber  # or: red, none
```

Use a full version tag or a commit SHA. There is no moving `v1` tag.

The Action installs `litmus-screener==1.3.0` from PyPI, the version of the Action
itself, and prints `litmus --version` to the log. The Action at tags up to v1.2.1
installs the latest release from PyPI, so it moves to new behaviour without a
change in your workflow.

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

Under `fail-on: none` an incomplete screen does not fail the step. The Action
writes a warning to the run, and `screening-status` says `incomplete`.

The step also fails when the screen cannot run or writes no report, whatever
`fail-on` says.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | The screen is complete and the verdict is below the --fail-on threshold. This is not approval or legal clearance. |
| 1 | The verdict met the --fail-on threshold. Get legal review before deployment. |
| 2 | The command could not run as asked: bad input, option, ruleset or file, or a file in a batch failed. There is no result to rely on. |
| 3 | `litmus verify`: the declared input does not match the hash in the report. |
| 4 | The screen is incomplete: required answers are missing, or the ruleset has no rules for some points. No threshold was met. This is not a pass. |

Exit 0 is weaker in three cases. `--fail-on none` exits 0 whatever the verdict or status. `--describe` can exit 0, but it is only a preview. The default `--fail-on red` exits 0 on AMBER, which still needs legal review and may rest on a `not_sure` answer; use `--fail-on amber` to stop on it. With a custom ruleset, "complete" means that every point has a rule, not that the rule is good. Gate on `summary.screening_status` being `complete` as well as the exit code.

The Action does not run `litmus verify` or `--describe`, so it ends with 0, 1,
2 or 4, or with the shell's own code if `litmus` could not start.

## Example: fail a pull request on amber

```yaml
name: Article 5 Screening
on: [pull_request]
permissions:
  contents: read
jobs:
  screen:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
        with:
          path: ai-system.yaml
          fail-on: amber
```

## Example: upload SARIF to code scanning

The job needs `security-events: write`. On private repositories, code scanning
needs a GitHub Code Security licence; see GitHub's page
[About code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning).
We ran this example on a pull request in a public repository: a red point
showed as an error annotation, and an amber point and an incomplete screening
status as warning annotations, each on its line of the declaration.

```yaml
permissions:
  contents: read
  security-events: write
jobs:
  screen:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - id: litmus
        uses: aiexponent/litmusai/.github/actions/litmusai-screen@v1.3.0
        with:
          path: ai-system.yaml
          output-format: sarif
      - if: ${{ !cancelled() && steps.litmus.outputs.report-path != '' }}
        uses: github/codeql-action/upload-sarif@v4
        with:
          sarif_file: ${{ steps.litmus.outputs.report-path }}
```

No alert means no rule gave red or amber on the declared facts. It is not legal clearance.

Not legal advice. Not a notified body.
