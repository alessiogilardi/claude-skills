"""Create an empty, fully tooled Python project. Standard library only."""

from __future__ import annotations

import keyword
import re
import sys
from pathlib import Path

NAME_PATTERN = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
IGNORED_FOR_EMPTINESS = {".DS_Store", ".idea"}


class ScaffoldError(Exception):
    """A problem the user can act on: reported without a traceback."""


def package_name(name: str) -> str:
    """The importable package of a kebab-case project name."""
    if not NAME_PATTERN.fullmatch(name):
        raise ScaffoldError(
            f"invalid project name {name!r}: use lowercase kebab-case, e.g. 'my-tool'"
        )
    package = name.replace("-", "_")
    if keyword.iskeyword(package) or package in sys.stdlib_module_names:
        raise ScaffoldError(f"{name!r} would shadow a Python keyword or standard module")
    return package


def _is_empty(folder: Path) -> bool:
    return all(entry.name in IGNORED_FOR_EMPTINESS for entry in folder.iterdir())


def _inside_git_work_tree(path: Path) -> bool:
    return any((folder / ".git").exists() for folder in (path, *path.parents))


def destination(cwd: Path, name: str, chosen: Path | None) -> Path:
    """Where the project goes: the folder itself if empty, else a subfolder named after it."""
    base = chosen if chosen is not None else cwd
    if not base.is_dir():
        raise ScaffoldError(f"the folder {base} does not exist")
    if _is_empty(base):
        target = base
    else:
        target = base / name
        if target.exists() and not (target.is_dir() and _is_empty(target)):
            raise ScaffoldError(f"{target} already exists and is not empty")
    if _inside_git_work_tree(target):
        raise ScaffoldError(f"{target} is inside a git repository: choose another folder")
    return target
