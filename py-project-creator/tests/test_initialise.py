"""End to end: creates real projects, so it needs network (uv installs the dev tools)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "scaffold.py"
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def run_cli(cwd: Path, python: str = "3.12") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--name", "my-tool",
            "--description", "A tool",
            "--author-name", "Zoë O'Brien",
            "--author-email", "zoe@example.com",
            "--python", python,
        ],
        cwd=cwd, env=ENV, capture_output=True, text=True,
    )  # fmt: skip


def git(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True)
    return out.stdout.strip()


@pytest.fixture(scope="module")
def created(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("work")
    result = run_cli(folder)
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == folder
    return folder


def test_initial_commit_and_tag(created: Path):
    assert git(created, "log", "--format=%s") == "🎉 Initial commit"
    assert git(created, "log", "--format=%an <%ae>") == "Zoë O'Brien <zoe@example.com>"
    assert git(created, "cat-file", "-t", "v0.0.0") == "tag"
    assert git(created, "branch", "--show-current") == "main"
    assert git(created, "status", "--porcelain") == ""
    assert (created / "uv.lock").is_file()


@pytest.mark.parametrize(
    ("message", "accepted"),
    [
        ("✨ Add x", True),
        ("🚑️ Fix x", True),
        ("🔀 Merge x", True),
        ("Merge branch 'x'", True),
        ('Revert "x"', True),
        ("Add x", False),
        ("Add x\n\n✨ body", False),
        ("✨ Add x\n\nCo-Authored-By: a <a@b.c>", False),
    ],
)
def test_commit_message_hooks(created: Path, message: str, accepted: bool):
    result = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t.t", "commit", "--allow-empty",
         "-q", "-m", message],
        cwd=created, env=ENV, capture_output=True, text=True,
    )  # fmt: skip
    assert (result.returncode == 0) is accepted, result.stdout + result.stderr
    if accepted:
        git(created, "reset", "-q", "--hard", "HEAD~1")


def test_failure_names_step_and_folder(tmp_path: Path):
    result = run_cli(tmp_path, python="3.99")
    assert result.returncode == 1
    assert "uv lock" in result.stderr
    assert str(tmp_path) in result.stderr
