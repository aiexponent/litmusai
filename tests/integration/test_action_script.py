"""L09: the shell the GitHub Action runs, executed here with the installed litmus."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
ACTION = ROOT / ".github" / "actions" / "litmusai-screen" / "action.yml"
BIN = Path(sys.executable).parent

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not ACTION.exists() or shutil.which("bash") is None,
    reason="needs bash, a POSIX environment and a repository checkout",
)

NONE_WARNING = (
    '::warning::LitmusAI: screening status is "{status}". This is not a pass. '
    "The job did not fail because fail-on is none."
)
VERDICT_ERROR = (
    '::error::LitmusAI: the verdict is "{verdict}" and meets the fail-on threshold. '
    "Get legal review before deployment."
)
GATE_ERROR = (
    '::error::LitmusAI: screening status is "{status}". This job accepts only "complete". '
    "See the report for what is missing."
)


@dataclass
class Run:
    code: int
    log: str
    outputs: dict[str, str]


def _step_script(name: str) -> str:
    steps: list[dict[str, Any]] = yaml.safe_load(ACTION.read_text(encoding="utf-8"))["runs"][
        "steps"
    ]
    return str(next(step["run"] for step in steps if step["name"] == name))


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    path = tmp_path / "workspace"
    path.mkdir()
    return path


@pytest.fixture
def action(workspace: Path, tmp_path: Path) -> Callable[..., Run]:
    """Run the "Run screening" step the way the runner does, in an empty workspace."""

    def run(path: str, *, shim: Path | None = None, **inputs: str) -> Run:
        output = tmp_path / "github_output"
        output.write_text("", encoding="utf-8")
        folders = [str(BIN), os.environ["PATH"]]
        if shim is not None:
            folders.insert(0, str(shim))
        env = {
            **os.environ,
            "PATH": os.pathsep.join(folders),
            "GITHUB_OUTPUT": str(output),
            "LITMUS_PATH": path,
            "LITMUS_FAIL_ON": inputs.get("fail_on", "red"),
            "LITMUS_FORMAT": inputs.get("output_format", "json"),
            "LITMUS_RULESET": inputs.get("ruleset", ""),
            "PYTHONPATH": "",
            "PYTHONSAFEPATH": "1",
        }
        done = subprocess.run(
            [
                str(shutil.which("bash")),
                "--noprofile",
                "--norc",
                "-eo",
                "pipefail",
                "-c",
                _step_script("Run screening"),
            ],
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        outputs = dict(
            line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines()
        )
        return Run(done.returncode, done.stdout + done.stderr, outputs)

    return run


def _commands(log: str) -> list[str]:
    """The workflow commands the runner would act on: those outside a stopped block."""
    commands: list[str] = []
    token = None
    for line in log.splitlines():
        line = line.lstrip()
        if token is not None:
            if line == f"::{token}::":
                token = None
        elif line.startswith("::stop-commands::"):
            token = line.removeprefix("::stop-commands::")
        elif line.startswith("::"):
            commands.append(line)
    assert token is None, "workflow commands were never switched back on"
    return commands


def _incomplete(declare: Callable[..., Path]) -> str:
    return str(declare("incomplete.yaml", {"influence": None}))


def test_complete_clear_passes(
    action: Callable[..., Run], declare: Callable[..., Path], workspace: Path
) -> None:
    run = action(str(declare()))

    assert run.code == 0, run.log
    assert run.outputs == {
        "exit-code": "0",
        "verdict": "clear",
        "screening-status": "complete",
        "report-path": "litmusai-report.json",
        "ruleset-source": "bundled",
    }
    assert _commands(run.log) == []
    assert (workspace / "litmusai-report.json").is_file()


@pytest.mark.parametrize("fail_on", ["red", "amber", "Red"])
def test_incomplete_fails_under_a_gate(
    action: Callable[..., Run], declare: Callable[..., Path], fail_on: str
) -> None:
    run = action(_incomplete(declare), fail_on=fail_on)

    assert run.code == 4, run.log
    assert run.outputs["exit-code"] == "4"
    assert run.outputs["screening-status"] == "incomplete"
    assert _commands(run.log) == [GATE_ERROR.format(status="incomplete")]


@pytest.mark.parametrize("fail_on", ["none", "NONE"])
def test_incomplete_passes_with_a_warning_under_none(
    action: Callable[..., Run], declare: Callable[..., Path], fail_on: str
) -> None:
    run = action(_incomplete(declare), fail_on=fail_on)

    assert run.code == 0, run.log
    assert run.outputs["screening-status"] == "incomplete"
    assert _commands(run.log) == [NONE_WARNING.format(status="incomplete")]


def test_threshold_met_keeps_exit_1(
    action: Callable[..., Run], declare: Callable[..., Path]
) -> None:
    path = declare(
        "red.yaml", {"outputs.emotion_inferences": True, "deployment_context.workplace": True}
    )

    run = action(str(path), output_format="sarif")

    assert run.code == 1, run.log
    assert run.outputs["verdict"] == "red"
    assert run.outputs["report-path"] == "litmusai-report.sarif"
    assert _commands(run.log) == [VERDICT_ERROR.format(verdict="red")]


def test_an_incomplete_red_says_first_that_it_is_red(
    action: Callable[..., Run], declare: Callable[..., Path]
) -> None:
    changes = {
        "outputs.emotion_inferences": True,
        "deployment_context.workplace": True,
        "inputs": None,
    }

    run = action(str(declare("red.yaml", changes)))

    assert run.code == 1, run.log
    assert _commands(run.log) == [
        VERDICT_ERROR.format(verdict="red"),
        GATE_ERROR.format(status="incomplete"),
    ]


def test_the_verdict_error_holds_no_text_from_the_report(
    action: Callable[..., Run], tmp_path: Path
) -> None:
    report = '{"summary": {"overall_verdict": "red\\n::error::x", "screening_status": "complete"}}'
    shim = _shim(tmp_path, f"printf '%s' '{report}' > litmusai-report.json\nexit 1")

    run = action("system.yaml", shim=shim)

    assert run.code == 1, run.log
    assert _commands(run.log) == [
        "::error::LitmusAI: the report has no verdict this Action can read."
    ]


@pytest.mark.parametrize(
    "inputs",
    [
        {"fail_on": "redd"},
        {"fail_on": ""},
        {"fail_on": "--fail-on=none"},
        {"output_format": "SARIF "},
        {"ruleset": "x.json --fail-on none"},
        {"ruleset": "--fail-on=none"},
    ],
)
def test_bad_input_fails_without_a_report(
    action: Callable[..., Run],
    declare: Callable[..., Path],
    workspace: Path,
    inputs: dict[str, str],
) -> None:
    run = action(str(declare()), **inputs)

    assert run.code == 2, run.log
    assert run.outputs == {"exit-code": "2"}
    assert not (workspace / "litmusai-report.json").exists()


@pytest.mark.parametrize("path", ["no-such.yaml", "--help", "--fail-on=none", ""])
def test_no_declaration_fails_and_the_stale_report_is_removed(
    action: Callable[..., Run], workspace: Path, path: str
) -> None:
    (workspace / "litmusai-report.json").write_text(
        '{"summary": {"overall_verdict": "clear", "screening_status": "complete"}}',
        encoding="utf-8",
    )

    run = action(path)

    assert run.code == 2, run.log
    assert run.outputs == {"exit-code": "2"}
    assert not (workspace / "litmusai-report.json").exists()


def test_paths_with_spaces_and_a_leading_dash(
    action: Callable[..., Run], declare: Callable[..., Path], workspace: Path
) -> None:
    (workspace / "my rules").mkdir()
    shutil.copyfile(
        ROOT / "src/litmusai/_data/ruleset/ruleset-2024-1689-v1.2.json",
        workspace / "my rules" / "custom rules.json",
    )
    shutil.copyfile(declare(), workspace / "-my system.yaml")

    run = action("-my system.yaml", ruleset="my rules/custom rules.json")

    assert run.code == 0, run.log
    assert run.outputs["ruleset-source"] == "explicit"


def test_workspace_python_files_are_not_imported(
    action: Callable[..., Run], declare: Callable[..., Path], workspace: Path
) -> None:
    planted = 'open("imported-from-workspace", "w").close()\n'
    for name in ("json.py", "secrets.py", "yaml.py", "litmusai.py"):
        (workspace / name).write_text(planted, encoding="utf-8")

    run = action(str(declare()))

    assert run.code == 0, run.log
    assert not (workspace / "imported-from-workspace").exists()


def _shim(tmp_path: Path, body: str) -> Path:
    """A stand-in for litmus that writes what the test asks for."""
    folder = tmp_path / "shim"
    folder.mkdir()
    script = folder / "litmus"
    script.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    script.chmod(0o755)
    return folder


def test_report_without_a_status_cannot_pass(action: Callable[..., Run], tmp_path: Path) -> None:
    shim = _shim(
        tmp_path,
        """echo '{"summary": {"overall_verdict": "clear"}}' > litmusai-report.json""",
    )

    run = action("system.yaml", shim=shim)

    assert run.code == 4, run.log
    assert run.outputs["screening-status"] == "not_recorded"
    assert _commands(run.log) == [GATE_ERROR.format(status="not_recorded")]


def test_report_text_cannot_reach_the_outputs_or_the_log_commands(
    action: Callable[..., Run], tmp_path: Path
) -> None:
    shim = _shim(
        tmp_path,
        """printf '%s' '{"summary": {"overall_verdict": "clear\\ninjected=1", """
        """"screening_status": "complete"}}' > litmusai-report.json\n"""
        """echo '::add-mask::red'\nprintf '  ::warning::forged'""",
    )

    run = action("system.yaml", shim=shim)

    assert run.code == 2, run.log
    assert run.outputs["verdict"] == "unknown"
    assert "injected" not in run.outputs
    assert _commands(run.log) == [
        "::error::LitmusAI: the report has no verdict this Action can read."
    ]


@pytest.mark.parametrize(("verdict", "fail_on"), [("red", "red"), ("amber", "amber")])
def test_a_verdict_at_the_threshold_cannot_end_0(
    action: Callable[..., Run], tmp_path: Path, verdict: str, fail_on: str
) -> None:
    report = f'{{"summary": {{"overall_verdict": "{verdict}", "screening_status": "complete"}}}}'
    shim = _shim(tmp_path, f"echo '{report}' > litmusai-report.json")

    run = action("system.yaml", shim=shim, fail_on=fail_on)

    assert run.code == 1, run.log
    assert _commands(run.log) == [VERDICT_ERROR.format(verdict=verdict)]


def test_a_saved_ruleset_is_named_and_warned_about(
    action: Callable[..., Run], declare: Callable[..., Path]
) -> None:
    ruleset = ROOT / "tests/fixtures/rulesets/acme-corp-signed-v1.0.json"
    subprocess.run([str(BIN / "litmus"), "use-ruleset", str(ruleset)], check=True)

    run = action(str(declare()), fail_on="none")

    assert run.outputs["ruleset-source"] == "saved"
    assert "::warning::LitmusAI used a ruleset saved on this runner with use-ruleset." in _commands(
        run.log
    )


@pytest.mark.parametrize(("status", "code"), [(2, 2), (127, 127), (1, 1)])
def test_a_failed_screen_is_not_read(
    action: Callable[..., Run], tmp_path: Path, status: int, code: int
) -> None:
    write = "" if status == 1 else "echo '{}' > litmusai-report.json\n"
    shim = _shim(tmp_path, f"{write}exit {status}")

    run = action("system.yaml", shim=shim)

    assert run.code == code, run.log
    assert run.outputs == {"exit-code": str(code)}


def test_no_report_after_exit_0_fails(action: Callable[..., Run], tmp_path: Path) -> None:
    run = action("system.yaml", shim=_shim(tmp_path, "exit 0"))

    assert run.code == 2, run.log
    assert _commands(run.log) == ["::error::LitmusAI wrote no report."]
