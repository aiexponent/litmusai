"""Loading a declaration: repeated keys, line numbers and the path reports carry."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from litmusai.cli.commands.init import _TEMPLATE
from litmusai.cli.main import app
from litmusai.declarations import load_declaration
from litmusai.errors import InputError
from litmusai.files import _folder_names_a_user, _repository_names_a_user, repository_path
from litmusai.models import SystemDescription

REPOSITORY = Path(__file__).parents[2]
SHIPPED = [
    *sorted((REPOSITORY / "examples").glob("*.yaml")),
    *sorted((REPOSITORY / "tests" / "fixtures" / "portfolio").glob("*.yaml")),
]

BASE = """\
name: Door sensor
version: "1"
provider: Example GmbH
purpose: Counts visitors.
system_description: An infrared beam counts people.
deployment_jurisdictions: [EU]
output_consumed_in_eu: true
subject_population:
  categories: [general_public]
outputs:
  emotion_inferences: true
  individual_scores: false
"""  # 12 lines


def write(folder: Path, text: str, name: str = "system.yaml") -> Path:
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


class TestRepeatedKeys:
    @pytest.mark.parametrize(
        ("extra", "key", "line", "first"),
        [
            ("outputs:\n  emotion_inferences: false\n", "outputs", 13, 10),
            ("  emotion_inferences: false\n", "outputs.emotion_inferences", 13, 11),
            ('"name": Other\n', "name", 13, 1),
            (
                "generative_media:\n  safeguards:\n    documented: true\n    documented: false\n",
                "generative_media.safeguards.documented",
                16,
                15,
            ),
            ("scope: {role: both, role: deployer}\n", "scope.role", 13, 13),
            # PyYAML turns a key tagged !!value into text, so it replaces the first one.
            ("!!value outputs: {}\n", "outputs", 13, 10),
            ("  !!value emotion_inferences: false\n", "outputs.emotion_inferences", 13, 11),
        ],
        ids=[
            "block",
            "nested",
            "quoted",
            "three levels",
            "one line",
            "value tag",
            "value tag inside",
        ],
    )
    def test_key_and_line_are_named(
        self, extra: str, key: str, line: int, first: int, tmp_path: Path
    ) -> None:
        path = write(tmp_path, BASE + extra)
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        message = caught.value.lines()[0]
        assert f"the key '{key}' on line {line} is repeated" in message
        assert f"already on line {first}" in message

    @pytest.mark.parametrize("command", ["screen", "verify"])
    def test_commands_exit_two(self, command: str, tmp_path: Path) -> None:
        report = tmp_path / "report.json"
        good = write(tmp_path, BASE, "good.yaml")
        runner = CliRunner()
        runner.invoke(app, ["screen", str(good), "-o", str(report)])
        bad = str(write(tmp_path, BASE + "outputs: {}\n"))
        args = ["screen", bad] if command == "screen" else ["verify", str(report), bad]
        result = runner.invoke(app, args)
        assert result.exit_code == 2
        assert result.stdout == ""
        assert "the key 'outputs' on line 13" in result.stderr

    def test_every_repeated_key_is_listed(self, tmp_path: Path) -> None:
        path = write(
            tmp_path, BASE + "name: a\nversion: b\nname: c\nscope: {role: both,\n  role: both}\n"
        )
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        lines = caught.value.lines()
        assert "'name' on line 13" in lines[0]
        assert "'version' on line 14" in lines[1]
        assert "'name' on line 15" in lines[2]
        assert "'scope.role' on line 17" in lines[3]

    def test_nested_and_outer_repeats_are_in_file_order(self, tmp_path: Path) -> None:
        path = write(tmp_path, BASE + "  emotion_inferences: false\nname: a\n")
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        lines = caught.value.lines()
        assert "'outputs.emotion_inferences' on line 13" in lines[0]
        assert "'name' on line 14" in lines[1]

    def test_same_key_in_different_blocks_is_fine(self, tmp_path: Path) -> None:
        path = write(tmp_path, BASE + "inputs: {other: a}\ndeployment_context: {other: b}\n")
        assert load_declaration(path).system.inputs.other == "a"

    @pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
    def test_shipped_files_load_as_before(self, path: Path) -> None:
        expected = SystemDescription.model_validate(
            yaml.safe_load(path.read_text(encoding="utf-8"))
        )
        assert load_declaration(path).system == expected

    def test_template_loads(self, tmp_path: Path) -> None:
        assert load_declaration(write(tmp_path, _TEMPLATE)).system.name == "My AI System"


class TestKeysThatCouldHideAnAnswer:
    """PyYAML would accept each of these, and the block in plain sight would not count."""

    REASON = "the merge key '<<' on line {} is not accepted, because it can hide an answer"

    @pytest.mark.parametrize(
        ("text", "line"),
        [
            # An empty block beside a merged one: the merged answers are dropped.
            (BASE.replace("outputs:\n", "answers: &a\n  outputs:\n", 1) + "<<: *a\n", 14),
            (BASE + "<<: {outputs: {}}\n", 13),
            (BASE + "  <<: {individual_scores: true}\n", 13),
            (BASE + "scope: {<<: {role: both}}\n", 13),
            (BASE + "<<: [{scope: {role: both}}]\n", 13),
            (BASE + "!!merge more: {scope: {role: both}}\n", 13),
            (BASE + "mitigations:\n  - {<<: {a: b}}\n", 14),
        ],
        ids=["empty beside merged", "top", "nested", "flow", "list", "tag", "inside a list"],
    )
    def test_a_merge_key_is_refused(self, text: str, line: int, tmp_path: Path) -> None:
        path = write(tmp_path, text)
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        assert caught.value.lines()[0] == (
            f"Error reading {path}: {self.REASON.format(line)}. "
            "Fix: write the fields out in full, then run again."
        )
        assert len(caught.value.lines()) == (3 if "&a" in text else 1)

    def test_the_red_example_cannot_be_hidden_by_a_merged_block(self, tmp_path: Path) -> None:
        """Before: COMPLETE, CLEAR and exit 0, with the red answers still in the file."""
        lines = (REPOSITORY / "examples" / "example-red.yaml").read_text("utf-8").splitlines()
        start = lines.index("outputs:")
        end = next(i for i in range(start + 1, len(lines)) if lines[i][:1].isalpha())
        answers = ["<<:", *(f"  {line}" for line in lines[start:end])]
        text = "\n".join([*lines[:start], *answers, "outputs: {}", *lines[end:]])
        hidden = yaml.safe_load(text)
        assert hidden["outputs"] == {}
        path = write(tmp_path, text)
        report = tmp_path / "r.json"
        result = CliRunner().invoke(app, ["screen", str(path), "-o", str(report)])
        assert result.exit_code == 2
        assert self.REASON.format(start + 1) in result.stderr
        assert not report.exists()

    @pytest.mark.parametrize("key", ["!!str {=: outputs}", "[outputs]", "{a: b}", "!!merge [a]"])
    def test_a_key_that_is_not_a_name_is_refused(self, key: str, tmp_path: Path) -> None:
        path = write(tmp_path, BASE + f"? {key}\n: {{}}\n")
        with pytest.raises(InputError, match="on line 13 is"):
            load_declaration(path)

    @pytest.mark.parametrize(
        ("old", "new", "reason"),
        [
            ("  emotion", "  other: 'dashboard\n  emotion", "from line 11 runs over line 12"),
            ("  emotion", '  other: "dashboard\nemotion', "from line 11 runs over line 12"),
            ("  emotion", "  other: 'a\n\n    b\n  emotion", "from line 11 runs over line 14"),
            ("[general_public]", "['x\n  y']", "from line 9 runs over line 10"),
            (
                "  emotion_inferences: true",
                "  other: !!str\n    =: a\n    b: c",
                "tag !!str on line 11",
            ),
            ("  emotion_inferences: true", "  other: !!binary bm8=", "tag !!binary on line 11"),
            (
                "outputs:\n  emotion",
                "outputs:\n !!map\n  other: 'x\n  emotion",
                "runs over line 13",
            ),
            ("  emotion_inferences: true", "  other: !!null shown", "tag !!null on line 11"),
            ("[EU]", "!!pairs [a: b]", "tag !!pairs on line 6"),
            ("[EU]", "!!set {EU}", "tag !!set on line 6"),
        ],
    )
    def test_text_that_shows_more_than_it_says(
        self, old: str, new: str, reason: str, tmp_path: Path
    ) -> None:
        text = BASE.replace(old, new)
        if new.count("'") % 2:
            text = text.replace("individual_scores: false", "individual_scores: false'")
        elif new.count('"') % 2:
            text = text.replace("  individual_scores: false", 'individual_scores: false"')
        yaml.safe_load(text)  # PyYAML itself accepts it
        with pytest.raises(InputError) as caught:
            load_declaration(write(tmp_path, text))
        assert reason in caught.value.problem

    @pytest.mark.parametrize(
        "value", ['"x,\n  emotion_inferences: true,\n  "', "x\n  emotion_inferences:true"]
    )
    def test_a_value_inside_braces_cannot_swallow_the_next_line(
        self, value: str, tmp_path: Path
    ) -> None:
        start = BASE.index("outputs:")
        text = f"{BASE[:start]}outputs: {{\n  other: {value},\n  individual_scores: false\n}}\n"
        assert "emotion_inferences" not in yaml.safe_load(text)["outputs"]
        with pytest.raises(InputError, match="the text from line 11 runs over line 12"):
            load_declaration(write(tmp_path, text))

    @pytest.mark.parametrize("line_end", ["\n", "\r\n"])
    @pytest.mark.parametrize(
        "outputs",
        [
            'outputs: {other: "x,\n  emotion_inferences: true"}',
            "outputs: {individual_scores: false,\n          other: 'x,\n"
            "            emotion_inferences: true'}",
            "outputs: {'other': 'x,\n  \"emotion_inferences\": true'}",
            "outputs: {other: x\n  emotion_inferences:true}",
            'outputs: {other: "x;\n  - emotion_inferences: true  "}',
            'outputs: {other: "emotion_inferences: true,\n  individual scores false"}',
            "mitigations: [{a: 'x,\n    emotion_inferences: true'}]",
            '? outputs\n: other: "x\n  emotion_inferences: true\n  "',
            '? outputs\n:   other: "x\n    emotion_inferences: true\n  "',
            'deployment_context: {other: "x,\n  workplace: y (staff)"}',
            "outputs: {\n  other:\n  emotion_inferences:true\n}",
            "outputs: {other: # c\n  emotion_inferences:true}",
            "outputs: {\n  'other':\n  'emotion_inferences: true'\n}",
            "outputs: {\n    individual_scores: false,\n  other:\n    emotion_inferences:true\n}",
            'outputs:\n  ? !!str\n# c\n      other\n  : "x\n      emotion_inferences: true"',
            "outputs:\n  !!str other:\n    emotion_inferences:true",
            "outputs:\n  ? other\n  :\n    emotion_inferences:true",
            'outputs:\n  !!str other: "x\n        emotion_inferences: true"',
            'outputs:\n  ? !!str\n      other\n  : "x\n      emotion_inferences: true"',
        ],
        ids=[
            "one line down",
            "aligned",
            "json",
            "no quote",
            "dash",
            "answer first",
            "in a list",
            "explicit key",
            "explicit key, indented",
            "short answer",
            "below its key",
            "below its key, comment",
            "below its key, quoted",
            "below a key further left",
            "comment after the tag",
            "below a tagged key",
            "below an explicit key",
            "tag before the key",
            "tag above the key",
        ],
    )
    def test_a_value_cannot_run_over_an_answer(
        self, outputs: str, line_end: str, tmp_path: Path
    ) -> None:
        """Before: the red example with its outputs written like this was CLEAR, exit 0."""
        text = f"{BASE[: BASE.index('outputs:')]}{outputs}\n"
        loaded = yaml.safe_load(text)
        assert not {"emotion_inferences", "workplace"} & {
            *loaded.get("outputs", {}),
            *loaded.get("deployment_context", {}),
        }
        path = tmp_path / "a.yaml"
        path.write_bytes(text.replace("\n", line_end).encode())
        with pytest.raises(InputError, match=r"the text (from|on) line 1[0-4] (runs over|is read)"):
            load_declaration(path)

    def test_text_that_talks_about_a_field_is_fine(self, tmp_path: Path) -> None:
        texts = [
            '"One purpose:\n    education: for all, and emotion_inferences\n    are off."',
            '"emotion_inferences: false, on one line"',
            '"In the\n    workplace: no recording of people takes place."',
            '"Kept on file.\n    notes: on file with the DPO"',
            "Counts\n    visitors, whatever their role is",
            '"Vendor model, version: 1, reports\n  a daily total."',
            '"Areas considered are education: no\n  student data is used."',
        ]
        for text in texts:
            path = write(tmp_path, BASE.replace("Counts visitors.", text))
            assert load_declaration(path).system.purpose

    def test_quoted_and_block_text_over_indented_lines_is_fine(self, tmp_path: Path) -> None:
        text = BASE.replace("Counts visitors.", '"Counts\n\n  visitors."').replace(
            "  emotion_inferences: true", "  other: |\n    emotion_inferences: true\n"
        )
        text += "mitigations:\n- 'one\n  two'\ndeployment_context:\n  other:\n    one\n    two\n"
        text += "scope: {role: both,\n  remote_identification: yes}\nmetadata: {owner:\n  ''}\n? inputs\n: ? other\n  : x\n"
        system = load_declaration(write(tmp_path, text)).system
        assert system.purpose == "Counts\nvisitors."
        assert system.mitigations == ["one two"]

    @pytest.mark.parametrize("odd", ["\u2028", "\u2029", "\x85", "\r"])
    def test_an_unusual_line_break_is_refused(self, odd: str, tmp_path: Path) -> None:
        path = tmp_path / "a.yaml"
        path.write_bytes(f"{BASE}# not answered yet{odd}scope: {{role: both}}\n".encode())
        with pytest.raises(InputError, match=rf"line 13 has .*U\+{ord(odd):04X}"):
            load_declaration(path)

    @pytest.mark.parametrize("odd", list("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"))
    def test_a_character_that_reorders_text_is_refused(self, odd: str, tmp_path: Path) -> None:
        path = write(tmp_path, BASE.replace("outputs:", f"outputs:  # {odd}note"))
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        assert caught.value.lines() == [
            f"Error reading {path}: line 10 has a character that changes the order text is shown "
            f"in (U+{ord(odd):04X}), which can hide an answer. Fix: remove it, then run again."
        ]

    def test_the_fix_for_a_type_tag_names_the_tag(self, tmp_path: Path) -> None:
        with pytest.raises(InputError) as caught:
            load_declaration(write(tmp_path, BASE + "mitigations: [!!binary bm8=]\n"))
        assert caught.value.lines()[0].endswith("Fix: remove the tag, then run again.")

    def test_hebrew_and_arabic_marks_are_fine(self, tmp_path: Path) -> None:
        text = "\u05e9\u05dc\u05d5\u05dd\u200f \u0645\u0631\u062d\u0628\u0627\u061c \u200e"
        load_declaration(write(tmp_path, BASE + f"mitigations: ['{text}']\n"))

    def test_a_file_over_the_limit_is_refused(self, tmp_path: Path) -> None:
        path = tmp_path / "large.yaml"
        exact = BASE.encode() + (b"# " + b"x" * 97 + b"\n") * 9_900
        exact += b"#" * (1_000_000 - len(exact))
        path.write_bytes(exact)  # as text, Windows would add a byte to every line
        load_declaration(path)
        path.write_bytes(exact + b"#")
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        assert caught.value.lines() == [
            f"Error reading {path}: the file is larger than 1 MB. "
            "Fix: check that this is the right file."
        ]

    def test_a_number_too_large_to_convert(self, tmp_path: Path) -> None:
        """PyYAML reads 1:10:10.5 as a number in base 60 and raises OverflowError."""
        path = write(tmp_path, BASE.replace('"1"', "1" + ":10" * 200 + ".5"))
        with pytest.raises(InputError, match="a value does not fit the type given for it"):
            load_declaration(path)

    def test_windows_line_ends_and_a_byte_order_mark(self, tmp_path: Path) -> None:
        path = tmp_path / "a.yaml"
        path.write_bytes(b"\xef\xbb\xbf" + BASE.replace("\n", "\r\n").encode())
        assert load_declaration(path).line_of("outputs.emotion_inferences") == 11

    @pytest.mark.parametrize(
        ("text", "problems"),
        [
            (
                BASE + "inputs: {other: &t x}\ndeployment_context: {other: *t}\n",
                [("anchor '&t'", 13), ("alias '*t'", 14)],
            ),
            (BASE.replace("outputs:\n", "outputs: &o\n"), [("anchor '&o'", 10)]),
            (BASE.replace("[EU]", "&e [EU]"), [("anchor '&e'", 6)]),
            ("&root\n" + BASE, [("anchor '&root'", 1)]),
            (BASE + "&k scope: {role: both}\n", [("anchor '&k'", 13)]),
            (
                BASE + "mitigations: &loop [*loop]\n",
                [("anchor '&loop'", 13), ("alias '*loop'", 13)],
            ),
        ],
        ids=["value", "block", "list", "whole file", "key", "loop"],
    )
    def test_an_anchor_or_an_alias_is_refused(
        self, text: str, problems: list[tuple[str, int]], tmp_path: Path
    ) -> None:
        path = write(tmp_path, text)
        with pytest.raises(InputError) as caught:
            load_declaration(path)
        reasons = [
            f"the {name} on line {line} is not accepted, because it can hide an answer"
            for name, line in problems
        ]
        fix = (
            "Fix: write the fields out in full. Put quotes around text that starts with & or *. "
            "Then run again."
        )
        assert caught.value.lines() == [
            f"Error reading {path}: {reasons[0]}. {fix}",
            *(f"  {reason}" for reason in reasons[1:]),
        ]

    def test_the_red_example_cannot_be_hidden_by_an_alias(self, tmp_path: Path) -> None:
        """Before: the file shows `emotion_inferences: *true` and the screen said CLEAR, exit 0."""
        text = (REPOSITORY / "examples" / "example-red.yaml").read_text("utf-8")
        text = text.replace("  emotion_inferences: true", "  emotion_inferences: *true")
        text = text.replace(
            "  behaviour_predictions: false", "  behaviour_predictions: &true false"
        )
        lines = text.splitlines()
        anchor = next(i for i, line in enumerate(lines) if "&true false" in line)
        alias = next(i for i, line in enumerate(lines) if "*true" in line)
        assert anchor < alias, "the anchor has to come first"
        assert yaml.safe_load(text)["outputs"]["emotion_inferences"] is False
        report = tmp_path / "r.json"
        result = CliRunner().invoke(app, ["screen", str(write(tmp_path, text)), "-o", str(report)])
        assert result.exit_code == 2
        assert f"the anchor '&true' on line {anchor + 1} is not accepted" in result.stderr
        assert not report.exists()

    def test_signs_inside_text_are_not_anchors(self, tmp_path: Path) -> None:
        text = BASE.replace("Counts visitors.", '"&true R&D" # &a *b').replace("[EU]", "['*EU']")
        system = load_declaration(write(tmp_path, text)).system
        assert (system.purpose, system.deployment_jurisdictions) == ("&true R&D", ["*EU"])

    def test_a_quoted_name_is_not_a_merge_key(self, tmp_path: Path) -> None:
        with pytest.raises(InputError, match="fields that are missing or not valid"):
            load_declaration(write(tmp_path, BASE + "'<<': {scope: {}}\n"))


class TestLineOf:
    @pytest.mark.parametrize(
        ("field", "line"),
        [
            ("name", 1),
            ("outputs", 10),
            ("outputs.individual_scores", 12),
            ("subject_population.categories", 9),
            ("outputs.other", 10),
            ("generative_media.safeguards.documented", 1),
            ("name.nothing", 1),
        ],
    )
    def test_block_style(self, field: str, line: int, tmp_path: Path) -> None:
        assert load_declaration(write(tmp_path, BASE)).line_of(field) == line

    def test_flow_style(self, tmp_path: Path) -> None:
        text = BASE + "inputs: {biometric: true,\n  other: x}\ndeployment_context: {other: x}\n"
        loaded = load_declaration(write(tmp_path, text))
        assert loaded.line_of("inputs.biometric") == 13
        assert loaded.line_of("inputs.other") == 14
        assert loaded.line_of("deployment_context.other") == 15

    def test_shipped_example(self) -> None:
        path = REPOSITORY / "examples" / "example-red.yaml"
        line = load_declaration(path).line_of("outputs.emotion_inferences")
        text = path.read_text(encoding="utf-8").splitlines()[line - 1]
        assert text.startswith("  emotion_inferences: true")


class TestRepositoryPath:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> Path:
        root = tmp_path / "repo"
        (root / "my systems").mkdir(parents=True)
        return root

    @pytest.mark.parametrize("git_is_a_file", [False, True])
    def test_relative_to_the_repository_from_any_folder(
        self, git_is_a_file: bool, repository: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        if git_is_a_file:
            (repository / ".git").write_text("gitdir: elsewhere")
        else:
            (repository / ".git").mkdir()
        path = write(repository / "my systems", BASE)
        for folder, typed in (
            (repository, Path("my systems/system.yaml")),
            (repository / "my systems", Path("system.yaml")),
            (repository.parent, path),
        ):
            monkeypatch.chdir(folder)
            assert repository_path(typed) == "my systems/system.yaml"
        assert load_declaration(path).path == "my systems/system.yaml"

    def test_outside_a_repository(self, repository: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        path = write(repository / "my systems", BASE)
        monkeypatch.chdir(repository)
        assert repository_path(path) == "my systems/system.yaml"
        assert repository_path(repository / "a\udcff.yaml") == "a\\udcff.yaml", (
            "a name that is not UTF-8 must still fit in a report"
        )
        other = repository.parent / "other"
        other.mkdir()
        monkeypatch.chdir(other)
        assert repository_path(path) == "system.yaml"
        assert repository_path(Path("../repo/my systems/system.yaml")) == "system.yaml"

        monkeypatch.setenv("HOME", str(repository))
        monkeypatch.setenv("USERPROFILE", str(repository))
        monkeypatch.chdir(repository.parent)
        assert repository_path(path) == "system.yaml", "the folder above home names the user"
        (repository.parent / ".git").mkdir()
        assert repository_path(path) == "system.yaml"
        (repository.parent / ".git").rmdir()
        (repository / ".git").mkdir()
        monkeypatch.setenv("HOME", str(repository / "home"))
        monkeypatch.setenv("USERPROFILE", str(repository / "home"))
        assert repository_path(path) == "my systems/system.yaml", "some CI jobs do this"
        (repository / ".git").rmdir()
        monkeypatch.chdir(path.anchor)
        assert repository_path(path) == "system.yaml"

        people = repository / "Users"
        (people / "bob" / "work").mkdir(parents=True)
        path = write(people / "bob" / "work", BASE)
        monkeypatch.setenv("HOME", str(people / "ann"))
        monkeypatch.setenv("USERPROFILE", str(people / "ann"))
        monkeypatch.chdir(people)
        assert repository_path(path) == "system.yaml", "another person's folder"
        monkeypatch.setenv("HOME", str(repository.parent / "root"))
        monkeypatch.setenv("USERPROFILE", str(repository.parent / "root"))
        for folder in (people, repository):
            monkeypatch.chdir(folder)
            assert repository_path(path) == "system.yaml", "whatever the home folder is"
        monkeypatch.chdir(people / "bob")
        assert repository_path(path) == "work/system.yaml"

        for repository_root, file in (
            ("/home", "/home/bob/a.yaml"),
            ("/Users", "/Users/bob/a.yaml"),
            ("/", "/x/a.yaml"),
        ):
            assert _repository_names_a_user(Path(repository_root), Path(file))
        assert not _repository_names_a_user(Path("/srv/home"), Path("/srv/home/x/a.yaml"))

        monkeypatch.setattr("litmusai.files._home", lambda: None)
        assert _folder_names_a_user(Path("/"), Path("/x/a.yaml"))

        def gone() -> Path:
            raise FileNotFoundError(2, "No such file or directory")

        monkeypatch.setattr(Path, "cwd", gone)
        assert repository_path(path) == "system.yaml"
