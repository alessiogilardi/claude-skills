# App (Composition Root)

One file per app, `<app>/app.py`, holding two independently callable
things — this replaces what an earlier version of this skill split across
`main.py` and `api/app.py`:

- **`create_app(config: AppConfig, postgres_config: PostgresConnectionConfig) -> FastAPI`**
  — the factory. Builds the `FastAPI` instance with its lifespan,
  registers every independent root config into the pywire container
  (`register_instance`, see [config.md](config.md)), registers exception
  handlers (see [exceptions.md](exceptions.md)), mounts every router (see
  [routers.md](routers.md)). Tests call this directly and never touch
  `main()` (see [testing.md](testing.md)'s `api_client` fixture).
- **`main() -> None`** — loads every root config (`AppConfig.load()`,
  `PostgresConnectionConfig.load()`, ...), calls `create_app`, starts
  uvicorn. This is the only place `uvicorn.run` is called, reached only
  via the `[project.scripts]` entry point
  (`serve = "<app>.app:main"`) — never at module import time.
  Importing `app.py`, which every test does indirectly through
  `create_app`, must never start a server.

```python
"""FastAPI application factory and process entry point."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from pywire import get_default_container
from pywire.fastapi import pywire_lifespan

from commons.clients import PostgresClient
from commons.configs import PostgresConnectionConfig

from .api.exception_handlers import register_exception_handlers
from .api.routers import health
from .configs import AppConfig
from .repositories import PostgresHealthRepository  # noqa: F401 — pywire registration
from .services import HealthCheckService  # noqa: F401 — pywire registration


def create_app(config: AppConfig, postgres_config: PostgresConnectionConfig) -> FastAPI:
    """Builds and configures the FastAPI application instance.

    `config` and `postgres_config` are independent root settings
    instances (see config.md) — neither nested inside the other, both
    registered directly, no extraction step.
    """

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

    app = FastAPI(title="<app> API", lifespan=_lifespan)
    get_default_container().register_instance(config, as_type=AppConfig)
    get_default_container().register_instance(postgres_config, as_type=PostgresConnectionConfig)
    register_exception_handlers(app)
    app.include_router(health.router)
    return app


def main() -> None:
    """Process entry point: load config, build the app, run it."""
    config = AppConfig.load()
    postgres_config = PostgresConnectionConfig.load()
    app = create_app(config, postgres_config)
    uvicorn.run(app, host=config.host, port=config.port)


if __name__ == "__main__":
    main()
```

`exception_handlers.py` and `routers/` stay under `api/` — only the
entry-point/factory pair moves out to the app's top level, since starting
a server isn't an API-specific concern.
