import subprocess
from pathlib import Path

import pytest
from scaffold import ScaffoldError, destination, package_name


def test_package_name():
    assert package_name("my-tool") == "my_tool"


@pytest.mark.parametrize("bad", ["My-Tool", "my_tool", "1tool", "a--b", "", "class", "logging"])
def test_bad_names(bad):
    with pytest.raises(ScaffoldError):
        package_name(bad)


def test_empty_folder_is_used(tmp_path):
    (tmp_path / ".DS_Store").touch()
    (tmp_path / ".idea").mkdir()
    assert destination(tmp_path, "my-tool", None) == tmp_path


def test_non_empty_folder_gets_a_subfolder(tmp_path):
    (tmp_path / "x").touch()
    assert destination(tmp_path, "my-tool", None) == tmp_path / "my-tool"


def test_chosen_folder_must_exist(tmp_path):
    with pytest.raises(ScaffoldError):
        destination(tmp_path, "my-tool", tmp_path / "missing")


def test_non_empty_subfolder_stops(tmp_path):
    (tmp_path / "x").touch()
    (tmp_path / "my-tool").mkdir()
    (tmp_path / "my-tool" / "y").touch()
    with pytest.raises(ScaffoldError):
        destination(tmp_path, "my-tool", None)


def test_never_inside_a_git_work_tree(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    with pytest.raises(ScaffoldError):
        destination(tmp_path, "my-tool", None)


# --- Task 2: templates and rendering ---------------------------------------------------------

import re  # noqa: E402
import tomllib  # noqa: E402

from scaffold import Project, render  # noqa: E402


@pytest.fixture
def rendered(tmp_path):
    project = Project(
        name="my-tool",
        description='Say "ciao" \\ però',
        python="3.15",
        author_name="Zoë O'Brien",
        author_email="zoe@example.com",
    )
    render(project, tmp_path)
    return tmp_path


def test_files(rendered):
    for path in [
        "pyproject.toml", ".gitignore", ".python-version", "README.md", "CLAUDE.md",
        ".pre-commit-config.yaml", ".github/dependabot.yml",
        ".github/workflows/ci.yml", ".github/workflows/release.yml",
        "templates/CHANGELOG.md.j2", "templates/.sections.md.j2",
        "templates/.release_notes.md.j2", "src/my_tool/__init__.py", "tests/.gitkeep",
    ]:
        assert (rendered / path).is_file(), path
    assert (rendered / "src/my_tool/__init__.py").read_text() == ""


def test_toml_survives_special_characters(rendered):
    data = tomllib.loads((rendered / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["description"] == 'Say "ciao" \\ però'
    assert data["project"]["authors"][0] == {"name": "Zoë O'Brien", "email": "zoe@example.com"}
    assert data["project"]["requires-python"] == ">=3.15"
    assert data["project"]["version"] == "0.0.0"
    assert data["project"]["dependencies"] == []


def test_no_placeholder_left(rendered):
    for path in rendered.rglob("*"):
        if path.is_file():
            assert not re.search(r"__[A-Z_]+__", path.read_text(encoding="utf-8")), path


def test_hook_and_parser_accept_the_same_emoji(rendered):
    options = tomllib.loads((rendered / "pyproject.toml").read_text(encoding="utf-8"))[
        "tool"
    ]["semantic_release"]["commit_parser_options"]
    hooks = (rendered / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "🔀" in options["allowed_tags"]
    assert all(tag in hooks for tag in options["allowed_tags"])


# --- Final review fixes ----------------------------------------------------------------------

from scaffold import main  # noqa: E402


def test_relative_chosen_folder_inside_a_repo_is_refused(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "sub" / "x").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    monkeypatch.chdir(repo / "sub")
    with pytest.raises(ScaffoldError):
        destination(Path.cwd(), "zed", Path("x"))


def test_dependabot_only_uses_what_the_docs_support_for_uv(rendered):
    text = (rendered / ".github/dependabot.yml").read_text(encoding="utf-8")
    assert "prefix-development" in text
    assert "dependency-type" not in text  # documented for other ecosystems, not for uv


def test_script_declares_its_python(tmp_path):
    first_lines = Path(__file__).resolve().parent.parent.joinpath("scripts/scaffold.py")
    assert "# requires-python" in first_lines.read_text(encoding="utf-8").split('"""')[0]


@pytest.mark.parametrize("empty", ["--author-name", "--author-email", "--description"])
def test_empty_inputs_fail_before_anything_is_written(tmp_path, monkeypatch, capsys, empty):
    monkeypatch.chdir(tmp_path)
    args = {
        "--name": "my-tool", "--description": "d", "--author-name": "A",
        "--author-email": "a@b.c", "--python": "3.12",
    }  # fmt: skip
    args[empty] = " "
    argv = [item for pair in args.items() for item in pair]
    assert main(argv) == 1
    assert "empty" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_unwritable_folder_is_a_clean_error(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "ro"
    folder.mkdir()
    folder.chmod(0o500)
    monkeypatch.chdir(tmp_path)
    try:
        code = main(["--name", "my-tool", "--description", "d", "--author-name", "A",
                     "--author-email", "a@b.c", "--python", "3.12", "--dir", str(folder)])  # fmt: skip
    finally:
        folder.chmod(0o700)
    assert code == 1
    assert "error:" in capsys.readouterr().err
