"""Loading a system declaration (system.yaml)."""

from __future__ import annotations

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
            # Keys merged in with `<<` come first, and the last one counts.
            matches = [(key, value) for key, value in node.value if key.value == name]
            if not matches:
                break
            key, node = matches[-1]
            line = key.start_mark.line + 1
        return line


def _identity(key: yaml.ScalarNode) -> tuple[str, str]:
    """What makes two keys the same once PyYAML has built the values."""
    if key.tag == "tag:yaml.org,2002:merge":
        return key.tag, ""  # any key with this tag merges, whatever it is called
    if key.tag == "tag:yaml.org,2002:value":
        return "tag:yaml.org,2002:str", key.value  # PyYAML turns it into text
    return key.tag, key.value


def _repeated_keys(root: yaml.Node) -> list[str]:
    """One sentence for every key given twice in one block, in file order."""
    found: list[tuple[int, str]] = []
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
            first_lines: dict[tuple[str, str], int] = {}
            for key, value in node.value:
                if not isinstance(key, yaml.ScalarNode):
                    continue  # a list or block as a key is refused by the constructor
                name, line = f"{prefix}{key.value}", key.start_mark.line + 1
                first = first_lines.get(_identity(key))
                if first is None:
                    first_lines[_identity(key)] = line
                else:
                    sentence = f"the key '{name}' on line {line} is repeated"
                    found.append((line, f"{sentence}; it is already on line {first}"))
                pending.append((f"{name}.", value))
    return [sentence for _, sentence in sorted(found, key=lambda item: item[0])]


def _parse(context: str, text: str) -> tuple[yaml.Node | None, Any]:
    """The YAML tree, which knows line numbers, and the values in it."""
    try:
        loader = yaml.SafeLoader(text)
        root = loader.get_single_node()
        if root is None:
            return None, None
        # PyYAML keeps the last of two equal keys, so a second one can hide an answer.
        repeated = _repeated_keys(root)
        if repeated:
            raise InputError(
                context, repeated[0], "keep one of them, then run again.", repeated[1:]
            )
        return root, loader.construct_document(root)
    except _YAML_ERRORS as exc:
        raise InputError(context, _yaml_problem(exc), "correct the file.") from exc


def load_declaration(path: Path) -> LoadedDeclaration:
    """Read and check a declaration. InputError on any failure."""
    context = f"reading {path}"
    root, raw = _parse(context, read_text(path))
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
