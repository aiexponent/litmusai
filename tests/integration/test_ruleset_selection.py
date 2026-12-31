"""One ruleset for every command: explicit path, then saved selection, then bundled."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from litmusai import __version__
from litmusai.categories import DEFAULT_RULESET_PATH, RULESET_DIR
from litmusai.cli.main import app
from litmusai.errors import RulesetError
from litmusai.models.ruleset import Ruleset
from litmusai.rulesets import is_bundled_content, load_ruleset, resolve_ruleset

PORTFOLIO = Path(__file__).parents[1] / "fixtures" / "portfolio"
RED = PORTFOLIO / "workplace_emotion_red.yaml"
BUNDLED_VERSION = "ruleset-2024-1689-v1.2"
BUNDLED_SOURCE = f"bundled with litmus-screener {__version__}"
RESET = "litmus use-ruleset --reset"


def litmus(*args: object) -> Result:
    return CliRunner().invoke(app, [str(a) for a in args])


@pytest.fixture
def config(isolated_home: Path) -> Path:
    return isolated_home / ".config" / "litmusai" / "active-ruleset.json"


@pytest.fixture
def custom(tmp_path: Path) -> Path:
    data = json.loads(DEFAULT_RULESET_PATH.read_text(encoding="utf-8"))
    data["ruleset_version"] = "local-test"
    path = tmp_path / "custom.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "systems"
    path.mkdir()
    (path / "red.yaml").write_bytes(RED.read_bytes())
    return path


def versions(folder: Path, tmp_path: Path) -> dict[str, str]:
    """The ruleset version each command reports."""
    single, batch = tmp_path / "r.json", tmp_path / "p.json"
    screen = litmus("screen", RED, "-o", single)
    assert screen.exit_code == 1, screen.output
    assert litmus("portfolio", folder, "-o", batch).exit_code == 0
    version_output = litmus("--version").stdout
    info_output = litmus("ruleset-info").stdout
    return {
        "screen": json.loads(single.read_text())["ruleset_version"],
        "portfolio": json.loads(batch.read_text())["ruleset"]["ruleset_version"],
        "--version": version_output.split("ruleset_version: ")[1].splitlines()[0],
        "ruleset-info": info_output.split("Ruleset version: ")[1].splitlines()[0],
    }


class TestResolution:
    def test_bundled_when_nothing_is_saved(self, folder: Path, tmp_path: Path) -> None:
        assert set(versions(folder, tmp_path).values()) == {BUNDLED_VERSION}

    def test_saved_selection_is_used_by_every_command(
        self, custom: Path, folder: Path, tmp_path: Path
    ) -> None:
        assert litmus("use-ruleset", custom).exit_code == 0
        assert set(versions(folder, tmp_path).values()) == {"local-test"}

    def test_explicit_path_wins(self, custom: Path, tmp_path: Path) -> None:
        litmus("use-ruleset", custom)
        output = tmp_path / "r.json"
        result = litmus("screen", RED, "--ruleset", DEFAULT_RULESET_PATH, "-o", output)
        assert result.exit_code == 1
        assert json.loads(output.read_text())["ruleset_version"] == BUNDLED_VERSION

    def test_selection_written_by_1_2_1_is_honoured(self, custom: Path, config: Path) -> None:
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"path": str(custom)}))
        resolved = resolve_ruleset()
        assert resolved.source == "saved"
        assert resolved.ruleset.ruleset_version == "local-test"

    def test_no_home_folder_means_bundled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def no_home() -> Path:
            raise RuntimeError("Could not determine home directory.")

        monkeypatch.setattr(Path, "home", no_home)
        assert resolve_ruleset().source == "bundled"
        assert litmus("use-ruleset", "--reset").exit_code == 0
        assert litmus("use-ruleset", DEFAULT_RULESET_PATH).exit_code == 2


def _delete(custom: Path, config: Path) -> None:
    custom.unlink()


def _corrupt_ruleset(custom: Path, config: Path) -> None:
    custom.write_text("{}")


def _break_rule(custom: Path, config: Path) -> None:
    data = json.loads(custom.read_text())
    data["rules"][0]["expression"] = "system.nope"
    custom.write_text(json.dumps(data))


def _config_not_json(custom: Path, config: Path) -> None:
    config.write_text("not json")


def _config_without_path(custom: Path, config: Path) -> None:
    config.write_text('{"path": " "}')


def _config_wrong_type(custom: Path, config: Path) -> None:
    config.write_text('{"path": 3}')


def _config_nul_in_path(custom: Path, config: Path) -> None:
    config.write_text('{"path": "a\\u0000b"}')


def _config_is_a_folder(custom: Path, config: Path) -> None:
    config.unlink()
    config.mkdir()


@pytest.mark.parametrize(
    "damage",
    [
        _delete,
        _corrupt_ruleset,
        _break_rule,
        _config_not_json,
        _config_without_path,
        _config_wrong_type,
        _config_nul_in_path,
        _config_is_a_folder,
    ],
)
class TestUnusableSelection:
    def test_every_command_stops_and_names_the_reset(
        self,
        damage: Callable[[Path, Path], None],
        custom: Path,
        config: Path,
        folder: Path,
        tmp_path: Path,
    ) -> None:
        litmus("use-ruleset", custom)
        damage(custom, config)
        output = tmp_path / "out.json"
        for args in (
            ["screen", RED, "-o", output],
            ["portfolio", folder, "-o", output],
            ["ruleset-info"],
        ):
            result = litmus(*args)
            assert result.exit_code == 2, result.output
            assert result.stdout == ""
            assert RESET in result.stderr.splitlines()[0]
        assert not output.exists()

        version = litmus("--version")
        assert version.exit_code == 2
        assert version.stdout == f"litmusai {__version__}\n"
        assert RESET in version.stderr

        explicit = litmus("screen", RED, "--ruleset", DEFAULT_RULESET_PATH, "-q")
        assert explicit.exit_code == 1

    def test_reset_works(
        self, damage: Callable[[Path, Path], None], custom: Path, config: Path
    ) -> None:
        litmus("use-ruleset", custom)
        damage(custom, config)
        result = litmus("use-ruleset", "--reset")
        if config.is_dir():
            assert result.exit_code == 2
            assert "delete it by hand" in result.stderr
            return
        assert result.exit_code == 0
        assert resolve_ruleset().source == "bundled"


def test_missing_ruleset_is_named(custom: Path) -> None:
    litmus("use-ruleset", custom)
    custom.unlink()
    first = litmus("screen", RED).stderr.splitlines()[0]
    assert str(custom.resolve()) in first
    assert "not found" in first


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX folder permissions")
def test_unreadable_config_folder_is_not_taken_for_no_selection(custom: Path, config: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root reads every folder")
    litmus("use-ruleset", custom)
    config.parent.chmod(0)
    try:
        with pytest.raises(RulesetError):
            resolve_ruleset()
    finally:
        config.parent.chmod(0o700)


@pytest.mark.skipif(sys.platform == "win32", reason="links need a privilege on Windows")
def test_a_link_to_nothing_is_not_taken_for_no_selection(config: Path) -> None:
    config.parent.mkdir(parents=True)
    config.symlink_to(config.parent / "gone.json")
    with pytest.raises(RulesetError):
        resolve_ruleset()
    assert litmus("use-ruleset", "--reset").exit_code == 0
    assert resolve_ruleset().source == "bundled"


class TestUseRulesetOptions:
    def test_reset_says_what_happened(self, custom: Path) -> None:
        litmus("use-ruleset", custom)
        first, second = litmus("use-ruleset", "--reset"), litmus("use-ruleset", "--reset")
        assert (first.exit_code, second.exit_code) == (0, 0)
        assert first.stdout == (
            f"Saved ruleset removed. The bundled ruleset is active: {BUNDLED_VERSION}.\n"
        )
        assert second.stdout == (
            f"No ruleset was saved. The bundled ruleset is active: {BUNDLED_VERSION}.\n"
        )

    def test_exactly_one_of_path_and_reset(self, custom: Path, config: Path) -> None:
        assert litmus("use-ruleset").exit_code == 2
        assert litmus("use-ruleset", custom, "--reset").exit_code == 2
        assert not config.exists()

    def test_relative_path_is_saved_as_absolute(
        self, custom: Path, config: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(custom.parent)
        litmus("use-ruleset", custom.name)
        assert Path(json.loads(config.read_text())["path"]) == custom.resolve()


class TestSourceIsPrinted:
    def _sources(self, folder: Path, *extra: object) -> list[str]:
        outputs = [
            litmus("screen", RED, *extra).stdout,
            litmus("screen", "--describe", "sorts invoices", *extra).stdout,
            litmus("portfolio", folder, *extra).stdout,
        ]
        lines = []
        for text in outputs:
            assert "\nRuleset: " in f"\n{text}"
            lines += [ln for ln in text.splitlines() if ln.startswith("Ruleset source: ")]
        assert len(lines) == len(outputs)
        return lines

    def test_each_source(self, custom: Path, folder: Path) -> None:
        assert set(self._sources(folder)) == {f"Ruleset source: {BUNDLED_SOURCE}"}
        explicit = self._sources(folder, "--ruleset", custom)
        assert set(explicit) == {f"Ruleset source: --ruleset, {custom}"}
        litmus("use-ruleset", custom)
        saved = self._sources(folder)
        assert set(saved) == {f"Ruleset source: saved selection, {custom.resolve()}"}

    def test_version_ends_with_the_source(self, custom: Path) -> None:
        assert litmus("--version").stdout.splitlines() == [
            f"litmusai {__version__}",
            f"ruleset_version: {BUNDLED_VERSION}",
            "ruleset_legal_status: UNREVIEWED",
            f"ruleset_source: {BUNDLED_SOURCE}",
        ]
        litmus("use-ruleset", custom)
        assert litmus("--version").stdout.splitlines()[-1] == (
            f"ruleset_source: saved selection, {custom.resolve()}"
        )

    def test_quiet_keeps_stdout_empty(self, custom: Path) -> None:
        result = litmus("screen", RED, "--quiet", "--ruleset", custom)
        assert result.exit_code == 1
        assert result.stdout == ""
        ruleset, status = result.stderr.splitlines()
        assert ruleset == f"Ruleset: local-test (--ruleset, {custom})"
        assert status.startswith("Screening status: INCOMPLETE. This is not a pass. Needed: ")

    def test_ruleset_info(self, custom: Path) -> None:
        assert f"Source: {BUNDLED_SOURCE}" in litmus("ruleset-info").stdout
        assert f"Source: {custom}" in litmus("ruleset-info", custom).stdout


class TestBundledContent:
    @pytest.mark.parametrize("path", sorted(RULESET_DIR.glob("*.json")), ids=lambda p: p.stem)
    def test_each_bundled_file(self, path: Path) -> None:
        ruleset = load_ruleset(path)
        assert ruleset.ruleset_version == path.stem
        assert is_bundled_content(ruleset)

    def test_the_version_string_is_not_enough(self) -> None:
        bundled = load_ruleset(DEFAULT_RULESET_PATH)
        data = bundled.model_dump()
        data["rules"] = data["rules"][:1]
        assert not is_bundled_content(Ruleset.model_validate(data))
        assert not is_bundled_content(bundled.model_copy(update={"ruleset_version": "other"}))
