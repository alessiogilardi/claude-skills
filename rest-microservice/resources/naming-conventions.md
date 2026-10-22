# Naming Conventions

- `*Service` is the fallback suffix for a `services/` class — prefer a more
  specific, already-established role suffix when one applies (`*Calculator`,
  `*Writer`, `*Evaluator`, `*Checker`, or a port-implementation name).
- `Entity` suffix for every class in `domain/entities/`.
- `Error` suffix for every class in `<app>/exceptions/` (`DatabaseUnavailableError`,
  not `DatabaseUnavailableException`) — see [exceptions.md](exceptions.md).
- `Request`/`Response` suffix for wire schemas in `<app>/api/schemas/`
  (`HealthResponse`, `ApiErrorResponse`) — see [routers.md](routers.md).
- `Client` suffix for every client class, wherever it lives —
  `commons/clients/`, a domain package's `commons/<domain>/clients/`, or an
  app-specific client — see [clients.md](clients.md).
- Enums live in their own `enums/` package, never in `models/`. Prefer
  `StrEnum` with `auto()` for values crossing a boundary (config, DB, JSON),
  unless the value is an external contract (already persisted, already sent
  over an API) — then it's a stated, commented exception.
