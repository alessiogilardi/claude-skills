import subprocess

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
