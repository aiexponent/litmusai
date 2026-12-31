"""L09: the Action installs the release it belongs to, and the release job checks it."""

from __future__ import annotations

import importlib.util
import re
import shutil
from pathlib import Path
from types import ModuleType

import pytest
import yaml

import litmusai

ROOT = Path(__file__).resolve().parents[2]

# The source distribution ships tests/ without .github/. A checkout has both.
pytestmark = pytest.mark.skipif(
    not (ROOT / ".github").exists() and not (ROOT / ".git").exists(),
    reason="no .github directory: not a repository checkout",
)


def _load_guard() -> ModuleType:
    path = ROOT / ".github" / "scripts" / "release_guard.py"
    spec = importlib.util.spec_from_file_location("release_guard", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def guard() -> ModuleType:
    return _load_guard()


@pytest.fixture
def version(guard: ModuleType) -> str:
    return str(guard.project_version(ROOT))


@pytest.fixture
def checkout(tmp_path: Path, version: str) -> Path:
    """A copy of the files the guard reads, ready for a release of this version."""
    for name in (
        "pyproject.toml",
        ".github/actions/litmusai-screen/action.yml",
        ".github/actions/litmusai-screen/README.md",
    ):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    (tmp_path / "docs").mkdir()
    ref = f"uses: aiexponent/litmusai/.github/actions/litmusai-screen@v{version}\n"
    (tmp_path / "README.md").write_text(ref, encoding="utf-8")
    (tmp_path / "docs" / "ci-integration.md").write_text(ref, encoding="utf-8")
    (tmp_path / "docs" / f"release-notes-v{version}.md").write_text("notes\n", encoding="utf-8")
    return tmp_path


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_repository_passes(guard: ModuleType) -> None:
    assert guard.check(ROOT, installed=litmusai.__version__) == []


def test_action_pin_equals_version(guard: ModuleType, version: str) -> None:
    action = ROOT / ".github" / "actions" / "litmusai-screen" / "action.yml"
    loaded = yaml.safe_load(action.read_text(encoding="utf-8"))

    assert loaded["inputs"]["package"]["default"] == f"litmus-screener=={version}"
    assert guard.action_default(action.read_text(encoding="utf-8")) == f"litmus-screener=={version}"
    assert litmusai.__version__ == version


def test_release_checkout_passes(guard: ModuleType, checkout: Path, version: str) -> None:
    assert guard.check(checkout, tag=f"v{version}") == []
    assert guard.main(["--root", str(checkout), "--tag", f"v{version}"]) == 0


@pytest.mark.parametrize(
    "pin",
    [
        "litmus-screener==1.2.9",
        "litmus-screener=={version} ",
        "litmus-screener>={version}",
        "litmus-screener",
    ],
)
def test_guard_detects_mismatch(
    guard: ModuleType, checkout: Path, version: str, pin: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _edit(
        checkout / ".github/actions/litmusai-screen/action.yml",
        f'default: "litmus-screener=={version}"',
        f'default: "{pin.format(version=version)}"',
    )

    assert guard.main(["--root", str(checkout)]) == 1
    assert "package input" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('-- "$LITMUS_PACKAGE"', "litmus-screener"),
        ("litmus --version 2>&1", "pip install litmus-screener\n        litmus --version 2>&1"),
        ("LITMUS_PACKAGE: ${{ inputs.package }}", "LITMUS_PACKAGE: litmus-screener"),
        (
            "rc=0\n        python -I",
            "rc=0\n        LITMUS_PACKAGE=litmus-screener\n        python -I",
        ),
        (
            "litmus --version 2>&1",
            "python -m pip --quiet install -U litmus-screener\n          true",
        ),
        ("litmus --version 2>&1", "pipx install litmus-screener\n          true"),
        ("litmus --version 2>&1", "pip install\\\n          litmus-screener"),
        ("litmus --version 2>&1", "uvx --from litmus-screener==1.2.1 litmus --version"),
        ("litmus --version 2>&1", "python -I -m pip wheel litmus_screener\n          true"),
        ("rc=0\n        python -I", "rc=0\n        read -r LITMUS_PACKAGE < x\n        python -I"),
        (
            "LITMUS_PACKAGE: ${{ inputs.package }}",
            "LITMUS_PACKAGE: ${{ inputs.package }}\n        LITMUS_PACKAGE: other",
        ),
    ],
)
def test_guard_detects_an_install_that_skips_the_pin(
    guard: ModuleType, checkout: Path, old: str, new: str
) -> None:
    _edit(checkout / ".github/actions/litmusai-screen/action.yml", old, new)

    assert any("only install" in problem for problem in guard.check(checkout))


def test_install_step_is_exactly_the_reviewed_one(guard: ModuleType) -> None:
    action = ROOT / ".github" / "actions" / "litmusai-screen" / "action.yml"
    steps = yaml.safe_load(action.read_text(encoding="utf-8"))["runs"]["steps"]
    step = next(step for step in steps if step["name"] == "Install LitmusAI")
    commands = [line.strip() for line in step["run"].splitlines() if not line.startswith("#")]

    assert step["env"]["LITMUS_PACKAGE"] == "${{ inputs.package }}"
    assert [line for line in commands if "-m pip" in line] == [guard.INSTALL_LINE]
    assert commands.index('echo "::stop-commands::$token"') < commands.index(guard.INSTALL_LINE)


def test_guard_detects_a_stale_package_in_the_action_readme(
    guard: ModuleType, checkout: Path, version: str
) -> None:
    readme = checkout / ".github/actions/litmusai-screen/README.md"
    _edit(readme, f"litmus-screener=={version}", "litmus-screener==1.2.9")

    assert any("litmus-screener==1.2.9" in problem for problem in guard.check(checkout))


def test_guard_detects_a_stale_version(guard: ModuleType, checkout: Path, version: str) -> None:
    _edit(checkout / "pyproject.toml", f'version = "{version}"', 'version = "9.9.9"')

    problems = guard.check(checkout, installed=version)

    assert any("package input" in problem for problem in problems)
    assert any("__version__" in problem for problem in problems)


@pytest.mark.parametrize("ref", ["v1", "v1.2.1", "main"])
def test_guard_detects_a_stale_action_ref(
    guard: ModuleType, checkout: Path, version: str, ref: str
) -> None:
    readme = checkout / ".github/actions/litmusai-screen/README.md"
    _edit(readme, f"litmusai-screen@v{version}", f"litmusai-screen@{ref}")

    assert any(f"@{ref}," in problem for problem in guard.check(checkout))


def test_a_ref_in_a_sentence_passes(guard: ModuleType, version: str) -> None:
    for after in (".", ",", ";", " |", "</code>", "`", ":", "!", "?", "]", "**", ")"):
        assert guard.check_refs("x.md", f"litmusai-screen@v{version}{after}", version) == []
    for other in (f"v{version}+build", f"v{version}~1", "$TAG", "${{ env.TAG }}", "*"):
        assert len(guard.check_refs("x.md", f"litmusai-screen@{other} ", version)) == 1


@pytest.mark.parametrize("named", ["litmus-screener == 1.2.1", "litmus_screener~=1.2.1"])
def test_other_ways_to_name_the_package_are_seen(
    guard: ModuleType, version: str, named: str
) -> None:
    assert len(guard.check_package_refs("x.md", f"pip install '{named}'.", version)) == 1


def test_other_documents_are_checked_at_release_only(
    guard: ModuleType, checkout: Path, version: str
) -> None:
    _edit(checkout / "docs" / "ci-integration.md", f"@v{version}", "@v1.2.1")
    old_notes = checkout / "docs" / "release-notes-v1.2.1.md"
    old_notes.write_text("litmusai-screen@v1.2.1\n", encoding="utf-8")

    assert guard.check(checkout) == []
    assert guard.check(checkout, tag=f"v{version}") == [
        f"docs/ci-integration.md: the Action is pinned to @v1.2.1, expected @v{version}."
    ]


@pytest.mark.parametrize("tag", ["v1.2.9", "v2.1.0", "{version}", "v{version}-rc1", ""])
def test_guard_detects_a_wrong_tag(
    guard: ModuleType, checkout: Path, version: str, tag: str
) -> None:
    problems = guard.check(checkout, tag=tag.format(version=version))

    assert any(problem.startswith("The tag is") for problem in problems)


def test_release_needs_its_notes(guard: ModuleType, checkout: Path, version: str) -> None:
    (checkout / "docs" / f"release-notes-v{version}.md").unlink()

    assert guard.check(checkout, tag=f"v{version}") == [
        f"docs/release-notes-v{version}.md is missing."
    ]


def _workflows() -> list[Path]:
    github = ROOT / ".github"
    return sorted(github.glob("workflows/*.yml")) + sorted(github.glob("actions/*/action.yml"))


def test_third_party_actions_are_pinned_by_commit() -> None:
    uses = [
        line.strip()
        for path in _workflows()
        for line in path.read_text(encoding="utf-8").splitlines()
        if re.match(r"\s*-?\s*uses:", line)
    ]

    assert uses
    for line in uses:
        assert re.search(r"uses: (\./|\S+@[0-9a-f]{40} # v\d)", line), line


def test_release_jobs_hold_only_the_permissions_they_need() -> None:
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    release = yaml.safe_load(text)
    jobs = release["jobs"]

    assert release["permissions"] == {"contents": "read"}
    assert jobs["publish-to-pypi"]["permissions"] == {"id-token": "write"}
    assert jobs["github-release"]["permissions"] == {"contents": "write"}
    assert "permissions" not in jobs["guard"]
    assert "permissions" not in jobs["build"]
    assert jobs["verify-release"]["permissions"] == {"contents": "read"}
    # PyPI's trusted publisher names this file and this environment.
    assert jobs["publish-to-pypi"]["environment"]["name"] == "pypi"


def test_release_guard_job_checks_tag_and_main_before_installing() -> None:
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(text)["jobs"]["guard"]["steps"]
    runs = [step.get("run", "") for step in steps]
    install = next(i for i, run in enumerate(runs) if "pip install" in run)
    tag = next(i for i, run in enumerate(runs) if 'release_guard.py --tag "$TAG_NAME"' in run)
    main = next(
        i
        for i, run in enumerate(runs)
        if "merge-base --is-ancestor HEAD refs/remotes/origin/main" in run
    )

    assert tag < install
    assert main < install
    assert steps[0]["with"]["fetch-depth"] == 0
