# Testing

**Optional for a small or fast-moving project** — see `SKILL.md`'s
"Complexity: what can be dropped" section before scaffolding this tier.
A throwaway PoC or an MVP whose job is to validate an idea fast doesn't
need a suite alongside it; add one once the code is actually meant to
last, rather than paying for durability upfront on something that might
be thrown away.

This file covers **mechanics**, not policy: layout, fixtures, markers, and
the per-layer wiring gotchas that are specific to this stack (pywire,
`BaseConfig`, FastAPI's `TestClient`). Deciding *what* to test for a given
class, and driving red/green/refactor, is the job of whichever TDD skill
is active in the session (e.g. `superpowers:test-driven-development`) —
this file exists so that skill isn't rediscovering pywire/config/FastAPI
plumbing from scratch every time.

## Layout

- `tests/` mirrors `src/` path-for-path — no `__init__.py` under any
  `tests/` directory, at any depth (one would collide with
  `src/<package>/`'s own namespace).
- One test module per source module (`test_<module>.py`), same
  one-scope-per-file instinct as everywhere else in this skill —
  `src/<app>/services/health_check_service.py` is tested by
  `tests/<app>/services/test_health_check_service.py`.
- `tests/conftest.py` (root) holds fixtures shared across the whole suite;
  a fixture used by only one subtree's tests goes in a `conftest.py`
  nested at that subtree instead of the root.

## Dependencies and pytest config

`pytest` and `pytest-asyncio` are dev dependencies
(`[dependency-groups].dev` in `pyproject.toml`), never a runtime
dependency. The project-wide pytest behavior lives in
`[tool.pytest.ini_options]`:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
addopts = "-m 'not integration'"
markers = [
    "integration: tests that require external services (Postgres, model downloads, ...)",
]
```

`asyncio_mode = "auto"` means an `async def test_...` needs no
`@pytest.mark.asyncio` decorator — write it exactly like a sync test.

## Unit vs. integration

`@pytest.mark.integration` marks any test that needs a real external
dependency to pass — a live Postgres instance, a real HTTP call, a model
download. `addopts = "-m 'not integration'"` means the default `pytest`
invocation (what CI and pre-commit run) skips them; run them explicitly
with `pytest -m integration`.

An integration test that needs connection settings for its external
dependency takes them from a dedicated fixture reading `TEST_*` env vars,
falling back to sane local-dev defaults — never a bare `ClassName(...)`
call hardcoding `localhost`. This is the same shape regardless of which
external dependency it's for (Postgres, a vector store, an object store):

```python
# tests/conftest.py
@pytest.fixture
def postgres_config() -> PostgresConnectionConfig:
    """Connection settings for the integration-test Postgres instance.

    Reads `TEST_POSTGRES_*` env vars so CI and local runs can point at
    different instances.
    """
    return PostgresConnectionConfig(
        host=os.environ.get("TEST_POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("TEST_POSTGRES_PORT", "5432")),
        user=os.environ.get("TEST_POSTGRES_USER", "postgres"),
        password=os.environ.get("TEST_POSTGRES_PASSWORD", "postgres"),
        dbname=os.environ.get("TEST_POSTGRES_DB", "<app>_test"),
    )
```

See [database.md](database.md) for standing the real instance up locally.

## Dependency substitution — project uses pywire

`container.register_instance(FakeX(), as_type=X)` before resolving the
component under test; `container.clear_instances()` afterwards, always in
a `finally` (or a fixture's teardown), so one test's substitution can
never leak into the next. The fake needs no pywire decorator at all —
`Autowired[X]` resolution only cares about the type it was registered as:

```python
async def test_call_raises_when_ping_fails() -> None:
    container = get_default_container()
    container.register_instance(_FakeFailingRepository(), as_type=PostgresHealthRepository)
    try:
        service = container.resolve(HealthCheckService)
        with pytest.raises(DatabaseUnavailableError):
            await service(None)
    finally:
        container.clear_instances()
```

An inherently-async resource (see [pywire.md](pywire.md)'s point 1, e.g.
`PostgresClient`) is opened/closed by the test itself around the
substitution, the same way the composition root does it — `await
client.open()` before registering it, `await client.close()` in the same
`finally` that clears the container.

## Dependency substitution — project does not use pywire

No container involved: pass the fake straight into the constructor
parameter the real dependency would occupy. Whatever wiring style
[repositories.md](repositories.md)/[services.md](services.md) describe for
a non-pywire project (explicit `__init__` args) is exactly what a test
constructs by hand — nothing pytest- or pywire-specific about it.

## Testing the API layer — `TestClient` and the `api_client` fixture

A router test builds the app through [app.md](app.md)'s `create_app(config,
postgres_config)` — never `main()`, which also starts uvicorn — and uses
`TestClient(app)` as a **context manager**. Only entering the context
actually runs the app's lifespan: that's what binds
`app.state.pywire_container` and opens any async resource
(`pywire_lifespan`, see [pywire.md](pywire.md)). A bare
`TestClient(app).get(...)` without the `with` block skips all of that and
fails or silently uses an unbound container.

```python
# tests/conftest.py
@pytest.fixture
def api_client(app_config, postgres_config):
    app = create_app(app_config, postgres_config)
    with TestClient(app) as client:
        yield client
```

Route handler tests then use `api_client.get("/health")` etc., and get
real request/response cycles through FastAPI's routing, dependency
resolution, and the registered exception handlers — this is what makes it
possible to test [exceptions.md](exceptions.md)'s handler-to-status
mapping end-to-end instead of only unit-testing the handler function in
isolation.

## Config classes (`BaseConfig` subclasses)

A settings class using `yaml_config_section` (see
[config.md](config.md)'s gotcha) reads and traverses its YAML file
**eagerly, inside `__init__`**, before any other source is merged — a
missing section raises `KeyError` even when every field is otherwise
supplied. Any test for such a class therefore:

- Uses `tmp_path` + `monkeypatch.chdir(tmp_path)` (or an equivalent
  working-directory override) with the section actually written to a real
  file on disk — never a bare `ClassName(**kwargs)` call relying on
  whatever `configs/app_config.yaml` happens to be at the repo root.
- Goes through `.load()`, not the raw constructor, to exercise the same
  source-layering path production code uses.

A `BaseConfig` subclass with no `yaml_config_section` (reads a file's
top-level keys, or is purely env-driven like `LoggingConfig`) doesn't hit
this — `tmp_path` isolation is still good practice for it, but a missing
file only ever falls back to field defaults, never raises.

## Mappers and `UseCase`/`AsyncUseCase`

Both are structured to need no substitution at all: a mapper (see
[mappers.md](mappers.md)) is a pure, stateless function/staticmethod, and
`UseCase.__call__`/`AsyncUseCase.__call__` (see [use-cases.md](use-cases.md))
delegates directly to `execute` with nothing else in between — call it
with a plain instance and plain input, assert on the output. No container,
no fixture, no fake required for either.
