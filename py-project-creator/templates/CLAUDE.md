# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

__NAME__: __DESCRIPTION__

The project starts empty: `src/__PACKAGE__/` holds no code yet and `tests/` no tests.
`README.md` (in Italian) covers development, commits and releases.

## Commands

```bash
uv sync && uv run prek install                  # setup, git hooks included
uv run pytest -n auto                           # all tests
uv run pytest tests/test_x.py -k <name>         # single test
uv run ruff check && uv run ruff format --check && uv run pyright
uv run prek run --all-files --stage pre-push    # everything CI runs
```

## Conventions

- Python __PYTHON__, `uv` for everything, `src/` layout. Pyright is strict on `src`.
- Ruff: line length 100, rules `E F I UP B SIM ASYNC C4 PT PTH RUF`.
- Code, docstrings and logs are in English; the README is in Italian.
- Commit with the `commit-moji` skill. The gitmoji that starts each subject also decides the next
  version, and the `commit-msg` hook rejects a subject without one and any `Co-authored-by`
  trailer, so commits carry none.

## Releases

A push to `main` is the release: `.github/workflows/release.yml` runs CI, then Python Semantic
Release picks the version from the commit emoji since the last tag (💥 major, minor below 1.0.0;
✨ minor; 🐛 🚑️ 🩹 ⚡️ 🔒️ 📦 🔥 ⏪️ patch; others nothing), commits `🔧 Release vX.Y.Z`, tags it and
publishes the GitHub Release with the wheel. So push `main` only when the user asks, after
telling them the version
`uvx --from python-semantic-release==10.7.0 semantic-release --noop version --print` shows. The
release owns `project.version`, `CHANGELOG.md`, `uv.lock`'s project version and the `v*` tags:
never edit them by hand. Changing the emoji set means updating
`[tool.semantic_release.commit_parser_options]` (every tag also in `allowed_tags`, with and
without U+FE0F), the `gitmoji` hook in `.pre-commit-config.yaml` and
`templates/.sections.md.j2`.
