"""Loading a system declaration (system.yaml)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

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


_KEY_TAGS = re.compile(r"(?:!\S*\s+(?:#[^\n]*\s+)*)*")  # with the comments after a tag


def _swallowed_lines(root: yaml.Node, text: str) -> list[str]:
    """One sentence for every value that runs over lines which can look like other fields.

    PyYAML allows it, so a quote or a missing comma can swallow the answers below it.
    Outside braces, lines that belong to a value are indented further than its key.
    Inside braces indentation says nothing, so a value there has to start and end
    on the line of its key.
    """
    lines = text.split("\n")

    def indent(number: int) -> int:
        return len(lines[number]) - len(lines[number].lstrip(" "))

    def key_position(key: yaml.Node) -> tuple[int, int]:
        """The line and the column of a name, which can come after `? ` or a type tag."""
        tags = _KEY_TAGS.match(text, key.start_mark.index)
        start = tags.end() if tags else key.start_mark.index
        number = key.start_mark.line + text.count("\n", key.start_mark.index, start)
        return number, start - (text.rfind("\n", 0, start) + 1)

    found = []
    visited: set[int] = set()
    # A node, the line of its key unless it is in a list, how far the key is indented,
    # and whether it is inside braces.
    pending: list[tuple[yaml.Node, int | None, int, bool]] = [(root, None, -1, False)]
    while pending:
        node, key_line, limit, braces = pending.pop()
        if id(node) in visited:
            continue
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            braces = bool(node.flow_style)
            pending += [(value, *key_position(key), braces) for key, value in node.value]
        elif isinstance(node, yaml.SequenceNode):
            pending += [(item, None, limit, braces) for item in node.value]
        elif isinstance(node, yaml.ScalarNode) and node.style not in ("|", ">"):
            first = node.start_mark.line
            if node.value and key_line is not None and first > key_line:
                # After `? key`, a value can follow a colon on the next line.
                alone = not lines[first][: node.start_mark.column].strip()
                if braces or (alone and indent(first) <= limit):
                    where = "inside braces" if braces else "which is not indented further"
                    sentence = f"the text on line {first + 1} is read as the value of the key above"
                    found.append((first, f"{sentence}, {where}"))
                    continue
            for number in range(first + 1, node.end_mark.line + 1):
                if lines[number].strip() and (braces or indent(number) <= limit):
                    why = "inside braces" if braces else "which is not indented under its key"
                    sentence = f"the text from line {first + 1} runs over line {number + 1}"
                    found.append((first, f"{sentence}, {why}"))
                    break
    return _in_file_order(found)


_MEGABYTES = 1  # a filled-in declaration is about 10 kB

# PyYAML ends a line at these; editors and Git do not, so text after one can sit
# unseen in what looks like a comment, and line numbers would be wrong.
_ODD_LINE_END = re.compile("\r(?!\n)|[\x85\u2028\u2029]")


# These show text in another order than the one it is read in. The plain marks for
# Hebrew and Arabic (U+200E, U+200F, U+061C) are not among them.
_REORDERS = re.compile("[\\u202a-\\u202e\\u2066-\\u2069]")


def _checked_characters(context: str, text: str) -> str:
    reorders = _REORDERS.search(text)
    if reorders:
        line = text.count("\n", 0, reorders.start()) + 1
        raise InputError(
            context,
            f"line {line} has a character that changes the order text is shown in "
            f"(U+{ord(reorders[0]):04X}), which can hide an answer",
            "remove it, then run again.",
        )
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


_WRITE_OUT = "write the fields out in full, then run again."
_WRITE_OUT_OR_QUOTE = (
    "write the fields out in full. Put quotes around text that starts with & or *. Then run again."
)
_REMOVE_TAG = "remove the tag, then run again."


def _parse(context: str, text: str) -> tuple[yaml.Node | None, Any]:
    """The YAML tree, which knows line numbers, and the values in it."""
    try:
        loader = yaml.SafeLoader(text)
        root = loader.get_single_node()
        if root is None:
            return None, None
        refused = [
            *((sentence, _WRITE_OUT) for sentence in _refused_keys(root)),
            *((sentence, _WRITE_OUT_OR_QUOTE) for sentence in _refused_names(text)),
            *((sentence, _REMOVE_TAG) for sentence in _refused_values(root)),
        ]
        if refused:
            first, fix = refused[0]
            raise InputError(context, first, fix, [sentence for sentence, _ in refused[1:]])
        swallowed = _swallowed_lines(root, text)
        if swallowed:
            fix = (
                "If a quote or a comma is missing, add it. If the value is right, put it on one "
                "line. Then run again."
            )
            raise InputError(context, swallowed[0], fix, swallowed[1:])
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
    root, raw = _parse(context, _checked_characters(context, read_text(path, _MEGABYTES)))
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
