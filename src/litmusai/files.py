"""Every file the CLI reads or writes goes through here, so failures read the same."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path, PurePath
from typing import Any

from litmusai.errors import InputError


def _reason(exc: OSError) -> str:
    if isinstance(exc, FileNotFoundError):
        return "file not found"
    return (exc.strerror or str(exc)).lower()


def read_text(path: Path, megabytes: int) -> str:
    """The file as UTF-8 text, with or without a byte order mark. Line ends stay as they are.

    A file over the limit is refused: no real one comes near it, and reading it could
    keep a CI job busy for minutes.
    """
    context = f"reading {path}"
    limit = megabytes * 1_000_000
    try:
        with path.open("rb") as file:
            data = file.read(limit + 1)
        if len(data) > limit:
            raise InputError(
                context,
                f"the file is larger than {megabytes} MB",
                "check that this is the right file.",
            )
        return data.decode("utf-8-sig")
    except OSError as exc:
        raise InputError(
            context, _reason(exc), "check the path and that you may read the file."
        ) from exc
    except UnicodeDecodeError as exc:
        raise InputError(
            context,
            f"the file is not UTF-8 text (byte {exc.start})",
            "save the file as UTF-8.",
        ) from exc
    except ValueError as exc:
        raise InputError(context, str(exc), "check the path.") from exc


_JSON_MEGABYTES = 10  # rulesets and reports


class _RepeatedKeyError(ValueError):
    pass


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A JSON object. Python keeps the last of two equal keys, so a second one can hide a value."""
    data = dict(pairs)
    if len(data) < len(pairs):
        counts = Counter(name for name, _ in pairs)
        repeated = next(name for name, count in counts.items() if count > 1)
        where = f" in the entry with id '{data['id']}'" if isinstance(data.get("id"), str) else ""
        raise _RepeatedKeyError(f"the key '{repeated}' is repeated{where}")
    return data


def read_json(path: Path) -> dict[str, Any]:
    """The JSON object in a file."""
    context = f"reading {path}"
    text = read_text(path, _JSON_MEGABYTES)
    try:
        data = json.loads(text, object_pairs_hook=_object)
    except json.JSONDecodeError as exc:
        raise InputError(
            context,
            f"not valid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}",
            "correct the file, or pass a JSON file.",
        ) from exc
    except _RepeatedKeyError as exc:
        raise InputError(context, str(exc), "keep one of them, then run again.") from exc
    except (ValueError, RecursionError) as exc:
        raise InputError(
            context, f"not usable JSON: {exc}", "correct the file, or pass a JSON file."
        ) from exc
    if not isinstance(data, dict):
        raise InputError(
            context, "the file does not hold a JSON object", "check that this is the right file."
        )
    return data


def exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError as exc:
        raise InputError(f"writing {path}", _reason(exc), "choose another path.") from exc


def list_folder(path: Path) -> list[Path]:
    """What is directly in a folder, sorted by name."""
    try:
        return sorted(path.iterdir())
    except OSError as exc:
        reason = "folder not found" if isinstance(exc, FileNotFoundError) else _reason(exc)
        raise InputError(
            f"reading {path}", reason, "pass a folder that you are allowed to read."
        ) from exc


def write_text(path: Path, text: str) -> None:
    """Write UTF-8 with Unix line endings. Never creates a folder."""
    context = f"writing {path}"
    try:
        path.write_bytes(text.encode("utf-8"))
    except FileNotFoundError as exc:
        raise InputError(
            context,
            f"the folder {path.parent} does not exist",
            "create the folder, or choose another path.",
        ) from exc
    except OSError as exc:
        raise InputError(
            context, _reason(exc), "choose a file path you are allowed to write."
        ) from exc
    except ValueError as exc:
        raise InputError(context, str(exc), "remove the characters named above.") from exc


def path_text(path: PurePath) -> str:
    """A path as a report can hold it. Bytes in a name that are not UTF-8 show as escapes."""
    return path.as_posix().encode("utf-8", "backslashreplace").decode("utf-8")


def _home() -> Path | None:
    try:
        return Path.home().resolve()
    except (OSError, RuntimeError):
        return None


_HOLDS_USERS = {"home", "users"}  # /home, /Users, C:\\Users


def _above_home(folder: Path) -> bool:
    home = _home()
    return home is not None and home != folder and home.is_relative_to(folder)


def _repository_names_a_user(folder: Path, file: Path) -> bool:
    """True when the path from this repository to the file may start with a user name.

    That is a path from the root, from a folder such as /home, or from a folder above
    the home folder the file is in. Some CI jobs keep the home folder in the repository.
    """
    root = folder.parent == folder.parent.parent
    if root and (folder == folder.parent or folder.name.lower() in _HOLDS_USERS):
        return True
    home = _home()
    return _above_home(folder) and home is not None and file.is_relative_to(home)


def _folder_names_a_user(folder: Path, file: Path) -> bool:
    """The same for a folder that is not a repository, where there is less to go by."""
    between = [parent for parent in file.parent.parents if parent.is_relative_to(folder)]
    return (
        folder == folder.parent
        or _above_home(folder)
        or any(parent.name.lower() in _HOLDS_USERS for parent in between)
    )


def repository_path(path: Path) -> str:
    """The path a report carries: never absolute, always with forward slashes.

    Relative to the git repository around the file, else to the current folder,
    else the file name alone, so a report shows no user or machine name.
    """
    resolved = path.resolve()
    for folder in resolved.parents:
        # .git is a file, not a folder, in worktrees and submodules.
        if (folder / ".git").exists() and not _repository_names_a_user(folder, resolved):
            return path_text(resolved.relative_to(folder))
    try:
        current = Path.cwd().resolve()
    except OSError:  # the current folder was deleted
        return path_text(PurePath(resolved.name))
    if resolved.is_relative_to(current) and not _folder_names_a_user(current, resolved):
        return path_text(resolved.relative_to(current))
    return path_text(PurePath(resolved.name))
