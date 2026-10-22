# Repositories

## What a repository is

A repository is the Interface Adapters ring's gateway: the one place a
service reads or writes data through an infra client (a DB pool, a file
system client, an external API client). It translates between the client's
raw shape (rows, tuples, files) and whatever the caller needs — never
business logic, only data access and shape translation.

- One repository per aggregate/table/view — not a catch-all data-access
  class for the whole app.
- Infra errors propagate unchanged (`psycopg.Error`, a file-IO error, ...).
  A repository never catches or translates them; the service layer is what
  turns an infra failure into a domain exception (see
  [exceptions.md](exceptions.md)).
- Method names describe the operation (`ping`, `fetch_by_id`, `load_one`) —
  never a generic `get`/`create`/`update`/`delete`. A repository is a
  Clean Architecture Gateway: an interface shaped by what its actual caller
  (the use case) needs, not a generic persistence vocabulary. A blanket
  CRUD interface is exactly the fat-interface anti-pattern ISP warns
  against — it forces every caller to depend on operations it doesn't use,
  and a change to any one of them risks affecting callers that never used
  it. Name each method for the specific thing it's asked to do.
- Sharing behavior across repositories for different aggregates goes
  through a generic, typed base, never an untyped one:

  ```python
  from abc import ABC
  from typing import Generic, TypeVar

  T = TypeVar("T")


  class BaseFileRepository(ABC, Generic[T]):
      """Shared load/save mechanics for a file-backed repository."""


  class SnapshotRepository(BaseFileRepository[SnapshotEntity]):
      """Reads and writes `SnapshotEntity` records."""
  ```

  Each subclass parametrizes the base with the entity it manages — the
  full ABC/Generic design guidance is its own topic, this only states the
  rule as it applies to repositories.

This holds regardless of whether the project uses pywire — pywire only
changes how the repository's dependencies are wired, never what the
repository is for.

## How dependencies are wired

This is a **project-wide** decision, not a per-package one: a project
either uses pywire everywhere or nowhere. Check whether `pywire` is a
dependency in `pyproject.toml` — whichever way that project has already
gone, every repository in it (`<app>/repositories/`, `commons/repositories/`,
anywhere) follows the same rule. Never mix the two styles across
repositories in the same project.

**Project uses pywire** — `@repository` decorator, dependencies as
class-level `Autowired[T]` fields, resolved by the container:

```python
from psycopg import sql
from pywire import Autowired, repository

from commons.clients import PostgresClient


@repository
class PostgresHealthRepository:
    client: Autowired[PostgresClient]

    async def ping(self) -> bool:
        rows = await self.client.fetch(sql.SQL("SELECT 1"))
        return rows == [(1,)]
```

**Project does not use pywire** — plain class, dependencies declared as
explicit `__init__` parameters, wired manually by whoever constructs it:

```python
class JsonRepository(BaseFileRepository[T]):
    def __init__(
        self, model_class: type[T] | None = None, *, file_system_client: LocalFileSystemClient
    ) -> None:
        super().__init__(model_class, file_system_client=file_system_client)
```
