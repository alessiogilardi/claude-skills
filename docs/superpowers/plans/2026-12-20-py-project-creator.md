# py-project-creator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A global skill that creates an empty, fully tooled Python project.

**Architecture:** `SKILL.md` collects and confirms the inputs, then runs `scripts/scaffold.py`
(stdlib only), which copies `templates/`, replaces placeholders, and initialises uv, git and hooks.

**Tech Stack:** Python stdlib, uv, ruff, pyright, pytest, prek, python-semantic-release, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-20-python-project-skill-design.md`

## Global Constraints
- Branch `feat/py-project-creator`. Gitmoji commits, no `Co-Authored-By`. No push, no merge unless asked.
- `scaffold.py` imports only the standard library.
- Generated project: no starter code, no tests, no runtime dependencies. README in Italian,
  everything else in English. Default Python `3.15`.
- Never modify the user's git config. Do not install the skill: the user copies it by hand.
- Tests run with `uv run --with pytest pytest py-project-creator/tests -v`.
- Source repos, referred to as `$HOME_REPOS`: `~/PycharmProjects/Personal/Home`.

## Review Focus
1. Destination inside an existing git work tree (e.g. a non-empty repo): stop, never nest a repo.
2. Description or author with quotes, backslashes or accents: `pyproject.toml` stays valid.
3. `git config user.name` unset: the initial commit and tag still succeed.
4. A step fails halfway (no network, Python unavailable): clear message naming the step and the
   folder to delete; non-zero exit.
5. Name that is a Python keyword or stdlib module (`class`, `logging`): rejected.

---

### Task 1: Names and destination

**Files:** Create `py-project-creator/scripts/scaffold.py`,
`py-project-creator/tests/test_scaffold.py`, `py-project-creator/tests/conftest.py` (puts
`scripts/` on `sys.path`).

**Produces:**
- `class ScaffoldError(Exception)`
- `package_name(name: str) -> str`
- `destination(cwd: Path, name: str, chosen: Path | None) -> Path`

- [ ] **Step 1: Write the failing tests**

```python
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
    (tmp_path / "my-tool").mkdir()
    (tmp_path / "my-tool" / "x").touch()
    with pytest.raises(ScaffoldError):
        destination(tmp_path, "my-tool", None)

def test_never_inside_a_git_work_tree(tmp_path):
    subprocess.run(["git", "init"], cwd=tmp_path, check=True)
    with pytest.raises(ScaffoldError):
        destination(tmp_path, "my-tool", None)
```

- [ ] **Step 2:** Run the tests. Expected: FAIL (import error).
- [ ] **Step 3:** Implement. Name regex `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`; reject
  `keyword.iskeyword` and `sys.stdlib_module_names`. A chosen folder follows the same
  empty / subfolder rule as `cwd`. Only `.DS_Store` and `.idea` are ignored for emptiness.
  A `.git` in the destination or any parent is an error.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `✨ Add name and destination rules to py-project-creator`.

### Task 2: Templates and rendering

**Files:** Create `py-project-creator/templates/`; modify `scaffold.py` and its test.

**Produces:**
- `@dataclass(frozen=True) class Project: name, description, python, author_name, author_email` (all `str`)
- `render(project: Project, dest: Path) -> None`

Templates are stored without leading dots; `render` maps the paths:

| Template | Generated | Source and changes |
|---|---|---|
| `pyproject.toml` | same | `$HOME_REPOS/rpi-deploy/pyproject.toml`, see below |
| `README.md`, `CLAUDE.md` | same | new; structure from `waste-calendar-bot/CLAUDE.md` (commands, conventions, releases) |
| `gitignore` | `.gitignore` | `rpi-deploy/.gitignore`, verbatim |
| `python-version` | `.python-version` | version only |
| `pre-commit-config.yaml` | `.pre-commit-config.yaml` | `waste-calendar-bot`, see below |
| `github/workflows/ci.yml`, `release.yml` | `.github/...` | `rpi-deploy`, verbatim (keeps pinned SHAs, `uv build`, wheel upload) |
| `github/dependabot.yml` | `.github/dependabot.yml` | see below |
| `changelog/.sections.md.j2`, `.release_notes.md.j2`, `CHANGELOG.md.j2` | `templates/...` | `rpi-deploy/templates`, verbatim |
| `package_init.py` | `src/<package>/__init__.py` | empty |
| `gitkeep` | `tests/.gitkeep` | empty; keeps pyright and pytest paths valid |

Placeholders, replaced with `str.replace` (not `string.Template`: workflows contain `${{ }}`):
`__NAME__`, `__PACKAGE__`, `__DESCRIPTION__`, `__PYTHON__` (`3.15`), `__PY_TARGET__` (`py315`),
and `__DESCRIPTION_TOML__`, `__AUTHOR_NAME_TOML__`, `__AUTHOR_EMAIL_TOML__`
(`json.dumps(value, ensure_ascii=False)`, unquoted in the template).

`pyproject.toml`: version `0.0.0`; `requires-python = ">=__PYTHON__"`; `dependencies = []`; no
`[project.scripts]`; `uv_build>=0.13.9,<0.14.0`; dev group `prek>=0.5.11`,
`pyright[nodejs]>=1.1.414`, `pytest>=9.2.0`, `pytest-xdist>=3.8.0`, `ruff>=0.17.6`; line-length
100; ruff select `E F I UP B SIM ASYNC C4 PT PTH RUF`; pyright `include = ["src", "tests"]`,
`strict = ["src"]`, `pythonVersion`; semantic_release sections as in rpi-deploy, with `🔀` added
to `other_allowed_tags` and `allowed_tags`.

`pre-commit-config.yaml`: same hooks, except
- pytest entry: `bash -c 'uv run pytest -n auto || [ $? -eq 5 ]'`
- new commit-msg hook `gitmoji`, `language: pygrep`, `args: [--negate, --multiline]`, entry
  `\A(<alternation of every allowed_tags value>|Merge |Revert )`

`dependabot.yml`, monthly: `github-actions` with prefix `🔧`; `uv` with `prefix: "📦"`,
`prefix-development: "🔧"`, and two groups by `dependency-type` (`production`, `development`).

- [ ] **Step 1: Write the failing tests** (fixture `rendered`: project `my-tool`, description
  `Say "ciao" \ però`, author `Zoë O'Brien`)

```python
def test_files(rendered):
    for path in ["pyproject.toml", ".gitignore", ".python-version", "README.md", "CLAUDE.md",
                 ".pre-commit-config.yaml", ".github/dependabot.yml",
                 ".github/workflows/ci.yml", ".github/workflows/release.yml",
                 "templates/CHANGELOG.md.j2", "src/my_tool/__init__.py", "tests/.gitkeep"]:
        assert (rendered / path).is_file(), path
    assert (rendered / "src/my_tool/__init__.py").read_text() == ""

def test_toml_survives_special_characters(rendered):
    data = tomllib.loads((rendered / "pyproject.toml").read_text())
    assert data["project"]["description"] == 'Say "ciao" \\ però'
    assert data["project"]["authors"][0]["name"] == "Zoë O'Brien"

def test_no_placeholder_left(rendered):
    for path in rendered.rglob("*"):
        if path.is_file():
            assert not re.search(r"__[A-Z_]+__", path.read_text()), path

def test_hook_and_parser_accept_the_same_emoji(rendered):
    tags = tomllib.loads((rendered / "pyproject.toml").read_text())[
        "tool"]["semantic_release"]["commit_parser_options"]["allowed_tags"]
    hooks = (rendered / ".pre-commit-config.yaml").read_text()
    assert all(tag in hooks for tag in tags)
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Write the templates and `render`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit `✨ Add the py-project-creator templates`.

### Task 3: Initialisation and CLI

**Files:** Modify `scaffold.py` and its test.

**Produces:**
- `initialise(project: Project, dest: Path) -> None`
- CLI: `uv run scaffold.py --name --description --author-name --author-email [--python 3.15]
  [--dir PATH]`; prints the destination; `ScaffoldError` goes to stderr with exit 1.

Order: `uv lock`, `uv sync`, `git init -b main`, `git add -A`, `uv run prek install`,
`uv run prek run --all-files --stage pre-push`, commit `🎉 Initial commit`, `git tag -a v0.0.0`.
Commit and tag pass `-c user.name=… -c user.email=…`. `--python` must match `^3\.\d+$`.

- [ ] **Step 1: Write the failing tests** (end to end, needs network; fixture `created` runs the
  CLI with `HOME`-independent git config: `GIT_CONFIG_GLOBAL=/dev/null`)

```python
def test_initial_commit_and_tag(created):
    assert git(created, "log", "--format=%s") == "🎉 Initial commit"
    assert git(created, "cat-file", "-t", "v0.0.0") == "tag"
    assert git(created, "status", "--porcelain") == ""

@pytest.mark.parametrize(("message", "ok"), [
    ("✨ Add x", True), ("🚑️ Fix x", True), ("🔀 Merge x", True),
    ("Merge branch 'x'", True), ('Revert "x"', True),
    ("Add x", False), ("Add x\n\n✨ body", False),
    ("✨ Add x\n\nCo-Authored-By: a <a@b.c>", False),
])
def test_commit_message_hooks(created, message, ok):
    result = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit",
                             "--allow-empty", "-m", message], cwd=created, capture_output=True)
    assert (result.returncode == 0) is ok

def test_failure_names_step_and_folder(tmp_path):
    result = run_cli(tmp_path, python="3.99")
    assert result.returncode == 1
    assert "uv lock" in result.stderr
    assert str(tmp_path) in result.stderr
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `initialise` and `main`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit `✨ Initialise the generated project with uv, git and hooks`.

### Task 4: Skill, docs and CI

**Files:** Create `py-project-creator/SKILL.md`, `.github/workflows/py-project-creator.yml`;
modify `skills.ps1`, `README.md`, `CLAUDE.md`.

- [ ] **Step 1:** Write `SKILL.md` (use superpowers:writing-skills). Frontmatter: `name:
  py-project-creator`; description triggers on creating a new Python project or repo. Flow:
  spec section "Flusso": ask name, description, Python; read `git config user.name` / `user.email`
  and ask the user to confirm (ask for whatever is missing); run the script; report the next
  steps (create the GitHub repo, `git remote add`, `git push -u origin main --follow-tags`; the
  push to `main` runs the release). Maintenance section: update pinned versions only on request,
  then run the tests.
- [ ] **Step 2:** Add `docs` and `.github` to `$SKIP_DIRS` in `skills.ps1`.
- [ ] **Step 3:** Add the skill to `README.md` and `CLAUDE.md`, with the manual copy command
  `cp -R py-project-creator ~/.claude-personal/skills/`.
- [ ] **Step 4:** Add the workflow: on push and pull request touching `py-project-creator/**` or
  the workflow; `permissions: contents: read`; checkout and setup-uv pinned to the SHAs in
  `rpi-deploy/ci.yml`; runs the test command in Global Constraints.
- [ ] **Step 5:** Run the tests. Expected: all PASS. Commit `✨ Add the py-project-creator skill`.

## Only verifiable on GitHub, after a push
- The workflows run and the first `✨` releases `v0.1.0` with its wheel.
- Dependabot's `dependency-type` groups for `uv`: the docs confirm `prefix-development` for
  `uv`, not the groups. Check on the first Dependabot run.
