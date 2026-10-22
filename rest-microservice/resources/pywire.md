# pywire — What Gets Decorated, What Gets `register_instance`d

Whether a project uses pywire at all is a project-wide decision, not a
per-component one (see [repositories.md](repositories.md) /
[services.md](services.md) — check `pyproject.toml`). This file assumes
pywire is adopted and answers the next question: for a given component,
does it get a pywire decorator, or is it built explicitly and handed to
the container?

## Decorated + `Autowired[T]` — the default

`@service`, `@repository`, `@provider`, `@client` + class-level
`Autowired[T]` fields, resolved by the container — the default for any
component whose construction and teardown are synchronous. Field
injection only, never constructor injection, for every decorated
component:

```python
@repository
class PostgresHealthRepository:
    client: Autowired[PostgresClient]
```

## `register_instance` — same mechanism, three different reasons

`container.register_instance(instance, as_type=SomeType)` hands the
container an already-built object instead of asking it to construct one.
Three distinct situations reach for it — same call, different motivation
each time:

**1. An inherently-async resource.** pywire (as of 0.8.0) has no async
support: `Container.resolve()` calls `__init__` synchronously, and
`@pre_destroy` explicitly rejects a coroutine function. A component whose
construction or teardown needs `await` (a connection pool, an async HTTP
client) cannot be pywire-managed at all. It is built and opened/closed
explicitly by the composition root (the app's lifespan, in `app.py`'s
`create_app`, see [app.md](app.md)), then registered for consumption:

```python
@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    client = PostgresClient(postgres_config)
    await client.open()
    get_default_container().register_instance(client, as_type=PostgresClient)
    try:
        async with pywire_lifespan(app):
            yield
    finally:
        await client.close()
```

Open the resource before entering `pywire_lifespan` (so it's available to
any startup diagnostic) and close it only after `pywire_lifespan`'s own
teardown completes (so a `@pre_destroy` hook on another bean can still
use it during shutdown). Consumers still autowire it normally
(`Autowired[PostgresClient]`) — only construction/teardown bypasses
pywire.

**Forward note**: revisit this if a future pywire release adds async
construction/teardown support — the resource could then become a normal
`@client` again, dropping the manual open/close choreography.

**2. A config/settings object.** `AppConfig`, `PostgresConnectionConfig`,
and every other `BaseConfig` subclass are data, not components the
container should construct: they're loaded imperatively from YAML/env at
the entry point (`app.py`'s `main()`, see [app.md](app.md)), before the
container graph is even built, and they have no dependencies for the
container to resolve. Each root config is loaded once and registered on
its own:

```python
# app.py
config = AppConfig.load()  # main()
postgres_config = PostgresConnectionConfig.load()  # main()
get_default_container().register_instance(config, as_type=AppConfig)  # create_app()
get_default_container().register_instance(postgres_config, as_type=PostgresConnectionConfig)  # create_app()
```

See [config.md](config.md) for why every root config is
independent (never nested inside another), the `yaml_config_section`
mechanism letting two configs share one file, and how a plain `BaseModel`
field nested inside a root config gets its own `register_instance` call
when a component needs only that narrower piece.

**3. A test double.** Substituting a fake for a real dependency in a unit
test: `container.register_instance(FakeX(), as_type=X)` before resolving
the component under test, `container.clear_instances()` after. The fake
needs no pywire decorator at all — only the type it's registered as
matters for `Autowired[X]` resolution elsewhere. See
[testing.md](testing.md).
