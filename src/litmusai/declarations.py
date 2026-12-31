"""Loading a system declaration (system.yaml)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from litmusai.errors import InputError, validation_details
from litmusai.files import read_text, repository_path
from litmusai.models.system import SystemDescription

# PyYAML raises these, besides YAMLError, for values it cannot convert: a date
# that does not exist, `!!int ""`, `!!bool maybe`, `!!timestamp x`.
_YAML_ERRORS = (
    yaml.YAMLError,
    ValueError,
    TypeError,
    LookupError,
    AttributeError,
    OverflowError,
    RecursionError,
)


def _yaml_problem(exc: Exception) -> str:
    """What PyYAML found and where, without its multi-line excerpt."""
    if isinstance(exc, yaml.MarkedYAMLError) and exc.problem:
        mark = exc.problem_mark
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        return f"not valid YAML: {exc.problem}{where}"
    if isinstance(exc, (yaml.YAMLError, ValueError)):
        return f"not valid YAML: {exc}"
    if isinstance(exc, RecursionError):
        return "not usable YAML: it is nested too deeply"
    return "not valid YAML: a value does not fit the type given for it"


@dataclass(frozen=True, slots=True)
class LoadedDeclaration:
    system: SystemDescription
    path: str  # as reports carry it, see `repository_path`
    root: yaml.MappingNode = field(repr=False, compare=False)

    def line_of(self, field_path: str) -> int:
        """The 1-based line of a field such as "outputs.emotion_inferences".

        When the file does not set the field, the line of the nearest parent it
        does set, or 1.
        """
        line = 1
        node: yaml.Node = self.root
        for name in field_path.split("."):
            if not isinstance(node, yaml.MappingNode):
                break
            match = next(((key, value) for key, value in node.value if key.value == name), None)
            if match is None:
                break
            key, node = match
            line = key.start_mark.line + 1
        return line


_MERGE_TAG = "tag:yaml.org,2002:merge"  # what an unquoted `<<` gets


def _blocks(root: yaml.Node) -> list[tuple[str, yaml.MappingNode]]:
    """Every block of keys in the file, with the dotted path in front of its keys."""
    found: list[tuple[str, yaml.MappingNode]] = []
    visited: set[int] = set()
    pending: list[tuple[str, yaml.Node]] = [("", root)]
    while pending:
        prefix, node = pending.pop()
        if id(node) in visited:  # an alias, possibly to one of its own parents
            continue
        visited.add(id(node))
        if isinstance(node, yaml.SequenceNode):
            pending += [(prefix, item) for item in node.value]
        elif isinstance(node, yaml.MappingNode):
            found.append((prefix, node))
            pending += [(f"{prefix}{key.value}.", value) for key, value in node.value]
    return found


def _in_file_order(found: list[tuple[int, str]]) -> list[str]:
    return [sentence for _, sentence in sorted(found, key=lambda item: item[0])]


def _refused_keys(root: yaml.Node) -> list[str]:
    """One sentence for every key that could change an answer without showing it."""
    found = []
    for _, block in _blocks(root):
        for key, _ in block.value:
            line = key.start_mark.line + 1
            if key.tag == _MERGE_TAG:
                why = f"the merge key '<<' on line {line} is not accepted"
                found.append((line, f"{why}, because it can hide an answer"))
            elif not isinstance(key, yaml.ScalarNode):
                # PyYAML can turn one into text: `? !!str {=: outputs}` is the key "outputs".
                found.append((line, f"the key on line {line} is a block or a list, not a name"))
    return _in_file_order(found)


def _refused_names(text: str) -> list[str]:
    """One sentence for every anchor and alias.

    After `&true false`, the value `*true` reads as the opposite of what the file shows.
    """
    found = []
    for token in yaml.scan(text, Loader=yaml.SafeLoader):
        if isinstance(token, yaml.AnchorToken):
            name = f"anchor '&{token.value}'"
        elif isinstance(token, yaml.AliasToken):
            name = f"alias '*{token.value}'"
        else:
            continue
        line = token.start_mark.line + 1 if token.start_mark else 1
        found.append(f"the {name} on line {line} is not accepted, because it can hide an answer")
    return found


def _refused_values(root: yaml.Node) -> list[str]:
    """One sentence for every value whose tag drops or encodes what the file shows."""
    found = []
    visited: set[int] = set()
    pending = [root]
    while pending:
        node = pending.pop()
        if id(node) in visited:
            continue
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            pending += [value for _, value in node.value]
            refused = node.tag != "tag:yaml.org,2002:map"
        elif isinstance(node, yaml.SequenceNode):
            pending += node.value
            refused = node.tag != "tag:yaml.org,2002:seq"
        else:
            shows_text = node.value.lower() not in ("", "~", "null")
            refused = node.tag == "tag:yaml.org,2002:binary" or (
                node.tag == "tag:yaml.org,2002:null" and shows_text
            )
        if refused:
            line = node.start_mark.line + 1
            tag = node.tag.replace("tag:yaml.org,2002:", "!!")
            found.append(
                (
                    line,
                    f"the type tag {tag} on line {line} is not accepted, because it can hide an answer",
                )
            )
    return _in_file_order(found)


def _swallowed_lines(root: yaml.Node, text: str) -> list[str]:
    """One sentence for every value that runs over lines not indented under its key.

    PyYAML allows it, so a quote or a missing comma can swallow the answers below it.
    The indent is that of the line the key is on: the start of a block moves with a type tag.
    """
    lines = text.split("\n")

    def indent(number: int) -> int:
        return len(lines[number]) - len(lines[number].lstrip(" "))

    found = []
    visited: set[int] = set()
    pending = [(root, -1)]  # a node and the indent of the line its key is on
    while pending:
        node, limit = pending.pop()
        if id(node) in visited:
            continue
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            pending += [(value, indent(key.start_mark.line)) for key, value in node.value]
        elif isinstance(node, yaml.SequenceNode):
            pending += [(item, limit) for item in node.value]
        elif isinstance(node, yaml.ScalarNode) and node.style not in ("|", ">"):
            first = node.start_mark.line
            for number in range(first + 1, node.end_mark.line + 1):
                if lines[number].strip() and indent(number) <= limit:
                    sentence = f"the text from line {first + 1} runs over line {number + 1}"
                    found.append((first, f"{sentence}, which is not indented under its key"))
                    break
    return _in_file_order(found)


def _field_names(model: type[BaseModel]) -> set[str]:
    names = set(model.model_fields)
    for info in model.model_fields.values():
        if isinstance(info.annotation, type) and issubclass(info.annotation, BaseModel):
            names |= _field_names(info.annotation)
    return names


_NAMES = sorted(_field_names(SystemDescription), key=len, reverse=True)
_LONG_NAMES = "|".join(name for name in _NAMES if "_" in name)
_WORDS = "|".join(name for name in _NAMES if "_" not in name)
# Spaces, blank lines and comments, which YAML allows around a colon.
_GAP = r"(?:[^\S\n]*(?:\#[^\n]*)?\n)*[^\S\n]*"
# A field name with a colon after it. A name that is also a common word, such as
# "education", counts only when an answer and nothing else follows.
_FIELD_IN_TEXT = re.compile(
    rf"(?<!\w)(?:(?P<long>{_LONG_NAMES})[\\\"']*{_GAP}:"
    rf"|(?P<word>{_WORDS})[\\\"']*{_GAP}:{_GAP}(?:!\S*\s+)?[\\\"']*"
    r"(?i:true|false|yes|no|on|off|y|n|t|f|1|0|not_sure)(?=[\\\"']*\s*(?:[,}\]\#\n]|$)))"
)


def _swallowed_fields(root: yaml.Node, text: str) -> list[str]:
    """One sentence for every value of more than one line that has a field of the declaration in it.

    Inside braces, or after `? key`, the lines a quote swallows can be indented like any others.
    Text after `|` or `>` is left alone: those say that text follows.
    """
    found = []
    visited: set[int] = set()
    pending = [root]
    while pending:
        node = pending.pop()
        if id(node) in visited:
            continue
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            pending += [value for _, value in node.value]
        elif isinstance(node, yaml.SequenceNode):
            pending += node.value
        elif (
            isinstance(node, yaml.ScalarNode)
            and node.style not in ("|", ">")
            and node.end_mark.line > node.start_mark.line
        ):
            field_name = _FIELD_IN_TEXT.search(text, node.start_mark.index, node.end_mark.index)
            if field_name:
                name = field_name["long"] or field_name["word"]
                line = node.start_mark.line + 1
                found.append((line, f"the text from line {line} has the field '{name}' inside it"))
    return _in_file_order(found)


# PyYAML ends a line at these; editors and Git do not, so text after one can sit
# unseen in what looks like a comment, and line numbers would be wrong.
_ODD_LINE_END = re.compile("\r(?!\n)|[\x85\u2028\u2029]")


def _checked_line_ends(context: str, text: str) -> str:
    odd = _ODD_LINE_END.search(text)
    if odd:
        line = text.count("\n", 0, odd.start()) + 1
        raise InputError(
            context,
            f"line {line} has an unusual line break (U+{ord(odd[0]):04X}), which can hide an answer",
            "replace it with a normal line break, then run again.",
        )
    return text.replace("\r\n", "\n")


def _repeated_keys(root: yaml.Node) -> list[str]:
    """One sentence for every key given twice in one block."""
    found = []
    for prefix, block in _blocks(root):
        first_lines: dict[tuple[str, str], int] = {}
        for key, _ in block.value:
            line = key.start_mark.line + 1
            # PyYAML turns a key tagged !!value into text.
            identity = key.tag.replace("2002:value", "2002:str"), key.value
            if identity in first_lines:
                sentence = f"the key '{prefix}{key.value}' on line {line} is repeated"
                found.append((line, f"{sentence}; it is already on line {first_lines[identity]}"))
            else:
                first_lines[identity] = line
    return _in_file_order(found)


def _parse(context: str, text: str) -> tuple[yaml.Node | None, Any]:
    """The YAML tree, which knows line numbers, and the values in it."""
    try:
        loader = yaml.SafeLoader(text)
        root = loader.get_single_node()
        if root is None:
            return None, None
        refused = [*_refused_keys(root), *_refused_names(text), *_refused_values(root)]
        if refused:
            fix = "write the fields out in full, then run again."
            raise InputError(context, refused[0], fix, refused[1:])
        swallowed = _swallowed_lines(root, text)
        if swallowed:
            fix = "close the quote or add the missing comma, or indent the text, then run again."
            raise InputError(context, swallowed[0], fix, swallowed[1:])
        fields = _swallowed_fields(root, text)
        if fields:
            fix = (
                "close the quote or add the missing comma. If the field name is part of the text, "
                "leave out the colon after it. Then run again."
            )
            raise InputError(context, fields[0], fix, fields[1:])
        # PyYAML keeps the last of two equal keys, so a second one can hide an answer.
        repeated = _repeated_keys(root)
        if repeated:
            fix = "keep the one that is true, then run again."
            raise InputError(context, repeated[0], fix, repeated[1:])
        return root, loader.construct_document(root)
    except _YAML_ERRORS as exc:
        raise InputError(context, _yaml_problem(exc), "correct the file.") from exc


def load_declaration(path: Path) -> LoadedDeclaration:
    """Read and check a declaration. InputError on any failure."""
    context = f"reading {path}"
    root, raw = _parse(context, _checked_line_ends(context, read_text(path)))
    if not isinstance(root, yaml.MappingNode) or not isinstance(raw, dict):
        raise InputError(
            context,
            "the file does not hold a declaration",
            "run litmus init to write a template.",
        )
    try:
        system = SystemDescription.model_validate(raw)
    except ValidationError as exc:
        raise InputError(
            context,
            "the declaration has fields that are missing or not valid",
            "correct the fields listed below.",
            validation_details(exc),
        ) from exc
    return LoadedDeclaration(system, repository_path(path), root)
