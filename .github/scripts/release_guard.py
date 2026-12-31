"""Fail unless the version, the GitHub Action pin and the release tag agree.

Standard library only, so the release job can run it before it installs anything.

    python .github/scripts/release_guard.py                    on every pull request
    python .github/scripts/release_guard.py --check-installed  after pip install
    python .github/scripts/release_guard.py --tag v1.3.0       before a release
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path, PurePosixPath

PACKAGE = "litmus-screener"
ROOT = Path(__file__).resolve().parents[2]
ACTION = PurePosixPath(".github/actions/litmusai-screen/action.yml")
ACTION_README = PurePosixPath(".github/actions/litmusai-screen/README.md")
INSTALL_LINE = 'python -I -m pip install -- "$LITMUS_PACKAGE" 2>&1 || rc=$?'
INSTALL_ENV = "LITMUS_PACKAGE: ${{ inputs.package }}"

_INSTALL_WORD = re.compile(r"\binstall\b")
_PACKAGE_NAME = re.compile(r"litmus[-_]screener", re.IGNORECASE)
_PACKAGE_REF = re.compile(rf"{_PACKAGE_NAME.pattern}\s*[=~]=\s*([0-9][0-9A-Za-z.]*)", re.IGNORECASE)
_ACTION_REF = re.compile(r"litmusai-screen@([^\s`'\"<|,;]+)")


def project_version(root: Path) -> str:
    with (root / "pyproject.toml").open("rb") as handle:
        return str(tomllib.load(handle)["project"]["version"])


def action_default(action_text: str) -> str | None:
    """The default of the Action's `package` input, or None if it is not written once."""
    blocks = re.findall(r"^  package:\n((?:    .*\n)+)", action_text, flags=re.MULTILINE)
    if len(blocks) != 1:
        return None
    defaults = re.findall(r'^    default: "([^"]*)"$', blocks[0], flags=re.MULTILINE)
    return defaults[0] if len(defaults) == 1 else None


def check_action(action_text: str, version: str) -> list[str]:
    problems = []
    expected = f"{PACKAGE}=={version}"
    default = action_default(action_text)
    if default != expected:
        problems.append(
            f"{ACTION}: the default of the package input is {default!r}, expected {expected!r}."
        )
    lines = [line.strip() for line in action_text.splitlines()]
    code = [line for line in lines if not line.startswith("#")]
    # Any other command with "install" in it, or another mention of the variable or
    # the package, could skip the pin.
    installs = [line for line in code if _INSTALL_WORD.search(line)]
    variable = [line for line in code if "LITMUS_PACKAGE" in line]
    package = [line for line in code if _PACKAGE_NAME.search(line)]
    if installs != [INSTALL_LINE] or variable != [INSTALL_ENV, INSTALL_LINE] or len(package) != 1:
        problems.append(f"{ACTION}: the only install must be the package input, as {INSTALL_LINE}.")
    return problems


def check_refs(name: PurePosixPath | str, text: str, version: str) -> list[str]:
    """Every `litmusai-screen@<ref>` must name this release."""
    refs = [ref.rstrip(".:!?)]*") for ref in _ACTION_REF.findall(text)]
    return [
        f"{name}: the Action is pinned to @{ref}, expected @v{version}."
        for ref in refs
        if ref != f"v{version}"
    ]


def check_package_refs(name: PurePosixPath | str, text: str, version: str) -> list[str]:
    """Every `litmus-screener==<version>` must name this release."""
    return [
        f"{name}: names {PACKAGE}=={named.rstrip('.')}, expected {version}."
        for named in _PACKAGE_REF.findall(text)
        if named.rstrip(".") != version
    ]


def installed_version() -> str:
    from litmusai import __version__

    return __version__


def check(root: Path, *, tag: str | None = None, installed: str | None = None) -> list[str]:
    version = project_version(root)
    problems = check_action((root / ACTION).read_text(encoding="utf-8"), version)
    action_readme = (root / ACTION_README).read_text(encoding="utf-8")
    problems += check_refs(ACTION_README, action_readme, version)
    problems += check_package_refs(ACTION_README, action_readme, version)
    if not _ACTION_REF.search(action_readme):
        problems.append(f"{ACTION_README}: no usage line pins the Action.")
    if installed is not None and installed != version:
        problems.append(f"litmusai.__version__ is {installed!r}, expected {version!r}.")
    if tag is None:
        return problems

    # Release only: the other documents and the release notes are written last.
    if tag != f"v{version}":
        problems.append(f"The tag is {tag!r}, expected 'v{version}' from pyproject.toml.")
    notes = PurePosixPath(f"docs/release-notes-v{version}.md")
    if not (root / notes).is_file():
        problems.append(f"{notes} is missing.")
    documents = [root / "README.md", *sorted((root / "docs").glob("*.md"))]
    for document in documents:
        if document.name.startswith("release-notes-"):
            continue
        name = document.relative_to(root).as_posix()
        problems += check_refs(name, document.read_text(encoding="utf-8"), version)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--tag", help="the release tag being published, for example v1.3.0")
    parser.add_argument(
        "--check-installed", action="store_true", help="also compare litmusai.__version__"
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    args = parser.parse_args(argv)

    installed = installed_version() if args.check_installed else None
    problems = check(args.root, tag=args.tag, installed=installed)
    for problem in problems:
        print(f"release guard: {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"release guard: version {project_version(args.root)} is consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
