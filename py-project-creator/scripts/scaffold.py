# /// script
# requires-python = ">=3.11"
# ///
"""Create an empty, fully tooled Python project. Standard library only."""

from __future__ import annotations

import argparse
import json
import keyword
import re
import subprocess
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
    # Resolved, so that a relative folder is checked against the repositories above it too.
    base = (chosen if chosen is not None else cwd).resolve()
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


PYTHON_PATTERN = re.compile(r"^3\.\d+$")


def _run(step: str, command: list[str], dest: Path) -> None:
    try:
        result = subprocess.run(command, cwd=dest, capture_output=True, text=True, check=False)
    except FileNotFoundError as error:
        raise ScaffoldError(f"step '{step}' needs `{command[0]}`, which is not installed") from error
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-15:])
        raise ScaffoldError(
            f"step '{step}' failed in {dest}:\n{tail}\n"
            f"Fix the cause, then delete the generated files in {dest} before trying again."
        )


def initialise(project: Project, dest: Path) -> None:
    """Lock and install the dependencies, set up git and its hooks, run every check, commit, tag."""
    identity = ["-c", f"user.name={project.author_name}", "-c", f"user.email={project.author_email}"]
    steps = [
        ("uv lock", ["uv", "lock"]),
        ("uv sync", ["uv", "sync"]),
        ("git init", ["git", "init", "-q", "-b", "main"]),
        ("git add", ["git", "add", "-A"]),
        ("prek install", ["uv", "run", "prek", "install"]),
        ("checks", ["uv", "run", "prek", "run", "--all-files", "--stage", "pre-push"]),
        ("git commit", ["git", *identity, "commit", "-q", "-m", "🎉 Initial commit"]),
        ("git tag", ["git", *identity, "tag", "-a", "v0.0.0", "-m", "v0.0.0"]),
    ]
    for step, command in steps:
        _run(step, command, dest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--description", required=True)
    parser.add_argument("--author-name", required=True)
    parser.add_argument("--author-email", required=True)
    parser.add_argument("--python", default="3.15")
    parser.add_argument("--dir", type=Path, help="an existing folder to create the project in")
    args = parser.parse_args(argv)
    try:
        if not PYTHON_PATTERN.fullmatch(args.python):
            raise ScaffoldError(f"invalid Python version {args.python!r}: use e.g. '3.15'")
        project = Project(
            args.name, args.description, args.python, args.author_name, args.author_email
        )
        for label, value in [
            ("description", project.description),
            ("author name", project.author_name),
            ("author email", project.author_email),
        ]:
            if not value.strip():
                raise ScaffoldError(f"the {label} is empty")
        package_name(project.name)
        dest = destination(Path.cwd(), project.name, args.dir)
        dest.mkdir(exist_ok=True)
        render(project, dest)
        initialise(project, dest)
    except (ScaffoldError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
