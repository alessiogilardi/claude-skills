# Services

## What a service is

A service is the Use Cases ring: this is where the actual application logic
of one use case lives — orchestrating domain rules through repositories and
domain objects. Unlike a repository (pure data access + shape translation),
a service is allowed, and expected, to contain business/application logic.

- Depends only on repositories and domain — **never on another service**.
  This is a team convention, not a Clean Architecture rule (checked: the
  book neither forbids nor endorses one use case calling another; ch33's
  only example of use-case sharing is inheritance between actor-specific
  variants of the *same* use case, not one use case invoking a different
  one). We keep it anyway: nesting a service inside another builds
  orchestration chains that get harder to test in isolation and to reason
  about independently. If two use cases genuinely share logic, extract it
  into `domain` or an explicit non-service helper — don't Autowire one
  service into another.
- Never talks to an infra client directly — always through a repository
  (see [repositories.md](repositories.md)).
- Never contains HTTP/framework concerns (status codes, request/response
  objects, routing) — routers stay thin controllers; that boundary is
  never crossed in either direction. A service's public contract is
  `<app>/models` business types in and out — never a wire `*Request`/
  `*Response` schema, never a raw `domain/entities` type — see
  [dtos.md](dtos.md) for the full round trip and where each mapper call
  belongs.
- Is the layer that turns an infra failure surfaced by a repository into a
  domain exception (see [exceptions.md](exceptions.md)) —
  the repository only lets the error propagate, the service is what
  catches and translates it.
- One responsibility per service — a service answers to one reason to
  change. A class accumulating unrelated operations for different callers
  should be split.

This holds regardless of whether the project uses pywire — pywire only
changes how the service's dependencies are wired, never what the service
is for.

## How dependencies are wired

Same project-wide decision as repositories (see
[repositories.md](repositories.md) — check whether `pywire` is a
dependency in `pyproject.toml`, apply uniformly across the whole project):

```python
from pywire import Autowired, service

from myapp.exceptions import DatabaseUnavailableError
from myapp.repositories import PostgresHealthRepository
from commons.use_cases import AsyncUseCase


@service
class HealthCheckService(AsyncUseCase[None, HealthStatus]):
    repository: Autowired[PostgresHealthRepository]

    async def execute(self, request: None) -> HealthStatus:
        try:
            connected = await self.repository.ping()
        except psycopg.Error as error:
            raise DatabaseUnavailableError(str(error)) from error
        return HealthStatus(status="ok", database_connected=connected)
```

Without pywire, the same class takes its repository as an explicit
`__init__` parameter instead of an `Autowired` field — no other change.

## Naming

See [naming-conventions.md](naming-conventions.md) — `*Service` is the
fallback suffix; prefer a more specific role suffix when one applies.

## Public contract shape

See [use-cases.md](use-cases.md) for the test deciding whether a service
should implement `UseCase`/`AsyncUseCase[T_In, T_Out]` or stay a plain
`@service` with an ordinary method signature.
