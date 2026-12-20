"""Create an empty, fully tooled Python project. Standard library only."""

from __future__ import annotations

import json
import keyword
import re
import sys
from dataclasses import dataclass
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


TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

# Template (relative to templates/) -> generated path. `{pkg}` is the package name.
# Dotfiles are stored without the dot: a `.gitignore` here would act on this repo.
FILES = {
    "pyproject.toml": "pyproject.toml",
    "README.md": "README.md",
    "CLAUDE.md": "CLAUDE.md",
    "gitignore": ".gitignore",
    "python-version": ".python-version",
    "pre-commit-config.yaml": ".pre-commit-config.yaml",
    "github/workflows/ci.yml": ".github/workflows/ci.yml",
    "github/workflows/release.yml": ".github/workflows/release.yml",
    "github/dependabot.yml": ".github/dependabot.yml",
    "changelog/.sections.md.j2": "templates/.sections.md.j2",
    "changelog/.release_notes.md.j2": "templates/.release_notes.md.j2",
    "changelog/CHANGELOG.md.j2": "templates/CHANGELOG.md.j2",
    "package_init.py": "src/{pkg}/__init__.py",
    "gitkeep": "tests/.gitkeep",
}


@dataclass(frozen=True)
class Project:
    name: str
    description: str
    python: str
    author_name: str
    author_email: str


def _toml(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def render(project: Project, dest: Path) -> None:
    """Write the project files into `dest`, replacing the placeholders."""
    package = package_name(project.name)
    values = {
        "__NAME__": project.name,
        "__PACKAGE__": package,
        "__DESCRIPTION__": project.description,
        "__PYTHON__": project.python,
        "__PY_TARGET__": "py" + project.python.replace(".", ""),
        "__DESCRIPTION_TOML__": _toml(project.description),
        "__AUTHOR_NAME_TOML__": _toml(project.author_name),
        "__AUTHOR_EMAIL_TOML__": _toml(project.author_email),
    }
    for template, target in FILES.items():
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        # Longest keys first: `__DESCRIPTION_TOML__` must not be eaten by `__DESCRIPTION__`.
        for key in sorted(values, key=len, reverse=True):
            text = text.replace(key, values[key])
        out = dest / target.format(pkg=package)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
