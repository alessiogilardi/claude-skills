---
name: py-project-creator
description: "Create a new, empty Python project with the standard tooling: uv, ruff, pyright (strict), pytest, prek hooks, GitHub Actions CI and automatic releases with python-semantic-release and gitmoji. Use when the user wants to start, create, scaffold or bootstrap a new Python project or repo. Does not update existing projects."
argument-hint: "[project-name]"
allowed-tools:
  - "Bash(uv run:*)"
  - "Bash(git config:*)"
  - Read
---

# py-project-creator

Creates an empty Python project (no code, no tests, no runtime dependencies) with everything
around the code ready: the checks, the CI and the releases. It only creates: it never touches
an existing project.

## Flow

1. **Ask** for what the user has not said: the project name (kebab-case, e.g. `my-tool`), a
   one-line description and the Python version (default `3.15`).
2. **Author:** read `git config user.name` and `git config user.email`, show them and ask the
   user to confirm or correct them. Ask for whichever is missing. Never write the git config:
   the values go to the script only.
3. **Folder:** the project is created where you are. If the current folder is empty (a
   `.DS_Store` or `.idea/` does not count) the project goes there, otherwise into a subfolder
   named after the project. If the user names a folder, it must already exist and follows the
   same rule. The script refuses a destination that is inside a git repository.
4. **Run**, from the folder the project is created in (the script does not need a network
   except for `uv`, which installs the tools):

   ```bash
   uv run <skill-dir>/scripts/scaffold.py --name <name> --description "<description>" \
     --author-name "<name>" --author-email "<email>" [--python 3.15] [--dir <folder>]
   ```

   It generates the files, runs `uv lock` and `uv sync`, makes the git repository on `main`,
   installs the hooks, runs every check, then commits `🎉 Initial commit` and tags `v0.0.0`.
   It prints the project folder. On failure it names the step that failed and the folder; fix
   the cause, delete the generated files and run it again.
5. **Report** the folder and the next steps, which the script does not do (no GitHub access,
   no push): create the repository on GitHub, then

   ```bash
   git remote add origin <url>
   git push -u origin main --follow-tags
   ```

   The first push runs the CI; the first `✨` commit after it releases `v0.1.0`.

## What the project contains

`pyproject.toml` (ruff, pyright strict on `src`, pytest, python-semantic-release), `uv.lock`,
`src/<package>/__init__.py` (empty), `tests/` (empty), `README.md` (Italian), `CLAUDE.md`,
`.gitignore`, `.python-version`, `.pre-commit-config.yaml`, `.github/workflows/{ci,release}.yml`,
`.github/dependabot.yml` and the changelog `templates/`.

Git hooks: whitespace, YAML, TOML, ruff and pyright at every commit; pytest too at every push; the
commit message must start with a gitmoji and must not carry `Co-authored-by`.

## Not included

Starter code, example tests, project types, `deploy.toml` for `rpi-deploy`, FastAPI, Telegram,
pywire, coverage, licence. The user adds them to the project when needed.

## Maintenance

The versions written in `templates/` (GitHub Actions pinned to a SHA, ruff, pyright, uv, the
action of python-semantic-release) are updated only when the user asks. Then run

```bash
uv run --with pytest --with pytest-xdist pytest py-project-creator/tests -n 4
```

(it creates real projects, so it needs network). A change to the gitmoji set must be made in the
same three places of the template as in the generated `CLAUDE.md`: `pyproject.toml`, the
`gitmoji` hook and `changelog/.sections.md.j2`.
