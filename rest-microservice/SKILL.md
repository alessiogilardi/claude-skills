---
name: rest-microservice
description: Use when structuring, scaffolding, or extending a Python REST microservice (FastAPI, optional pywire DI) — defines package layout, dependency wiring, model layering, exception handling, config loading, use-case conventions, and testing conventions.
---

# REST Microservice Conventions

A guide for structuring, creating, and updating Python REST microservices:
FastAPI for the API layer, pywire for dependency injection (when the project
adopts it), Pydantic v2 for models and settings, `uv` for packaging, Postgres
as the reference datastore. Domain-agnostic: every name below (`<app>`,
`health`, `orders`) is a placeholder.

## How to use this skill

- **Creating a new microservice** — follow "Workflow: new microservice"
  below, step by step.
- **Changing an existing one** — follow "Workflow: existing microservice".
- **A placement question** ("where does this class go, which decorator") —
  the package-layout table answers most of them.
- **A specific topic** — read the matching file under `resources/` before
  writing the code; each covers one convention in full, with code samples
  and the non-obvious gotchas behind it.
- **The microservice calls an LLM** (a chat/completion endpoint, an "ask a
  question" flow, anything wrapping OpenAI/OpenRouter/similar) — it is not
  just "another client": see [resources/clients.md](resources/clients.md)'s
  LLM exception, and load an LLM-agent skill (e.g. `llm-agents`) too if one
  is available in the session.

## Workflow: new microservice

1. **Settle the project-wide choices first** — each holds for the whole
   project, never mixed per file. Ask the user for any not already stated:
   - pywire or explicit constructor wiring ([resources/pywire.md](resources/pywire.md));
   - mapper shape: free functions or a class of `@staticmethod`s
     ([resources/mappers.md](resources/mappers.md));
   - which droppable tiers to scaffold — mappers, exceptions, tests (see
     "Complexity" below).
2. **Scaffold the skeleton**, in this order:
   - `pyproject.toml` managed by `uv`, with `serve = "<app>.app:main"`
     under `[project.scripts]`;
   - `src/` with the three top-level packages `<app>/`, `domain/`,
     `commons/` (see the layout below);
   - `commons/`: `BaseConfig`, `LoggingConfig` + `logging_setup.py`, the
     infra clients ([resources/config.md](resources/config.md),
     [resources/logging.md](resources/logging.md),
     [resources/clients.md](resources/clients.md));
   - non-code assets: `configs/app_config.yaml`, `example.env`, `.gitignore`
     entries for `.env` and `.volumes/`, `db/0001_*.sql` and
     `.docker/docker-compose.yaml` ([resources/database.md](resources/database.md));
   - `<app>/app.py` with `create_app` + `main` ([resources/app.md](resources/app.md)).
3. **Build one tracer-bullet slice end to end** — a `GET /health` that
   pings the database, through every tier the project kept: repository →
   service → mapper → schema → router → exception handler → tests.
4. **Done when** `uv run serve` starts, `GET /health` answers through the
   real database, and the unit test suite passes.

## Workflow: existing microservice

1. **Read the project's conventions before writing anything.** Check
   `pyproject.toml` for `pywire`; open one existing mapper, service, and
   router; note whether `<app>/exceptions/`, `commons/use_cases/`, and
   `tests/` exist. Existing code wins on every project-wide choice above.
   Where it contradicts a rule in this skill, point it out to the user
   instead of mixing the two styles.
2. **Add a feature as a vertical slice**, inside out, reading each linked
   resource for the step:
   1. entity in `domain/entities` ([resources/naming-conventions.md](resources/naming-conventions.md));
   2. schema change as a new numbered `db/*.sql` file ([resources/database.md](resources/database.md));
   3. repository ([resources/repositories.md](resources/repositories.md));
   4. business model in `<app>/models` and the service
      ([resources/services.md](resources/services.md),
      [resources/use-cases.md](resources/use-cases.md));
   5. mappers ([resources/mappers.md](resources/mappers.md), [resources/dtos.md](resources/dtos.md));
   6. wire schemas and router ([resources/routers.md](resources/routers.md));
   7. new domain exceptions and their handler ([resources/exceptions.md](resources/exceptions.md));
   8. registration in `app.py`: router mounted, every new pywire component
      imported so its decorator runs, every new root config loaded and
      `register_instance`d ([resources/app.md](resources/app.md));
   9. tests for each new module ([resources/testing.md](resources/testing.md)).
3. **Done when** every new component is reachable from `app.py`, every new
   env var has a line in `example.env`, and the test suite passes.

## Package layout and Clean Architecture rings

| Package | Ring | pywire decorator | Depends on |
|---|---|---|---|
| `domain/entities`, `enums` | Entities | none (plain data) | nothing |
| `<app>/services` | Use Cases | `@service` | repositories, domain |
| `<app>/repositories` | Interface Adapters (gateway) | `@repository` | infra clients (autowired) |
| `<app>/mappers` | Interface Adapters | none (static functions) | models, schemas |
| `<app>/api/schemas`, `routers` | Interface Adapters | none / `Autowired` in router signature | services |
| `<app>/providers` | Frameworks & Drivers | `@provider` | local I/O / environment (see `resources/providers.md`) |
| `commons/clients/*` | Frameworks & Drivers | see `resources/pywire.md` | third-party |
| `<app>/app.py` | Frameworks & Drivers (composition root) | — | everything |

**Dependency Rule**: `<app>` depends on `domain` and `commons`. `domain` and
`commons` never depend on `<app>`, and `commons` never depends on `domain`.
`domain` is the most stable layer — zero third-party dependencies beyond
Pydantic. With pywire, every service/repository/provider uses field
injection (`Autowired[T]` class attributes), never constructor injection.

**`domain` is a top-level package, exactly like `commons`** — a sibling of
`<app>` under `src/`, never nested inside it. Every table row and cross-
reference in this skill writes it as `domain/entities`, with no `<app>/`
prefix, for this reason — the same convention `commons/clients/*` follows.
Putting entities at `<app>/domain/entities` looks harmless but breaks the
Dependency Rule's framing (`<app>` depending on `domain`, not containing
it) and the parallel with `commons`; it also blocks reuse once a second app
module is added to the repository, which is the whole reason `domain` and
`commons` are split out from `<app>` in the first place.

```
src/
├── <app>/          # the app: services, repositories, api, app.py, ...
├── domain/          # Entities ring — entities/, enums/ — no <app>/ prefix
│   ├── entities/
│   └── enums/
└── commons/          # domain-agnostic infra — clients/, configs/, use_cases/, ...
```

## Non-code assets never live inside `src/`

Anything that isn't Python — YAML, SQL, prompt files, anything a module
reads at runtime rather than imports — lives in its own top-level
directory, a sibling of `src/`, never nested inside a package: the database
schema in `db/*.sql` (see [database.md](resources/database.md)), the app's
settings in `configs/app_config.yaml` (see [config.md](resources/config.md)),
an LLM prompt in `configs/<topic>/<name>.yaml` — never
`src/<app>/.../configs/*.yaml`.

Keeping these out of `src/` is what lets a config or prompt change without
touching packaged code, and what keeps `src/`'s own package boundaries
(`<app>/`, `domain/`, `commons/`) meaning "Python code", nothing else.

## `commons/` layout: package by domain, not by role

A capability in `commons/` that spans more than one architectural role
(a client plus its repository, a client plus supporting utils, etc.) gets
its own domain package with the roles nested inside it —
`commons/<domain>/{clients,repositories,services,utils,...}` — instead of
splitting the same domain across the top-level role-first folders.

```
# Right — one domain package, roles nested inside it
commons/file_system/
├── clients/        # LocalFileSystemClient, AsyncLocalFileSystemClient
└── repositories/    # JsonRepository, YamlRepository

# Wrong — the same domain scattered across role-first folders
commons/clients/file_system/            # LocalFileSystemClient, ...
commons/repositories/file_repository/   # JsonRepository, ...
```

**Exception**: a component with a single role and no domain of its own —
nothing else in `commons/` shares its lifecycle — stays flat, in the
role-first folder, instead of being wrapped in a one-file domain package:

```
commons/clients/postgres_client.py   # PostgresClient — used by several
                                      # domains, owned by none
commons/configs/base_config.py       # BaseConfig — shared settings base
commons/use_cases/use_case.py        # UseCase — generic protocol
```

## Complexity: what can be dropped for a small or fast-moving project

Not every rule here carries the same weight. The package layout (the ring
table above) and the Dependency Rule are structural — every project
follows them regardless of size. Three things are explicitly negotiable
when speed or a small scope matters more than long-term structure:

- **Mappers** — skip the `<app>/mappers/` tier by reusing one Pydantic
  model across two adjacent tiers (or collapsing model + schema into one
  class) instead of writing a translation for a distinction that doesn't
  earn its cost yet. See [resources/mappers.md](resources/mappers.md) and
  [resources/dtos.md](resources/dtos.md) (the full round trip this
  simplifies).
- **Exceptions** — skip `<app>/exceptions/` and
  `api/exception_handlers.py`; let a service/router raise
  `fastapi.HTTPException` directly, or let an unmapped failure surface as
  a generic `500`, instead of building a domain-exception hierarchy for a
  project that doesn't need distinguishable error semantics yet. See
  [resources/exceptions.md](resources/exceptions.md).
- **Testing** — a throwaway PoC or an MVP whose whole point is validating
  an idea fast doesn't need a test suite alongside it; writing one is time
  spent on durability the code isn't meant to have yet. Skip it until
  something is actually meant to last, then start applying
  [resources/testing.md](resources/testing.md) — retrofitting tests onto
  validated code later is not wasted work the way tests for a throwaway
  spike would have been.

Add any of the three back the moment the project actually grows into
needing it (model tiers genuinely diverging, more than one or two failure
modes the API must tell apart, code that's now expected to survive and be
maintained) — none of them is something a new microservice must scaffold
on day one. Every other component in this skill (repositories, services,
config, pywire's decorate-vs-`register_instance` split) applies regardless
of project size.

## Resources

| Topic | File | Read when |
|---|---|---|
| pywire: decorate vs `register_instance` | [resources/pywire.md](resources/pywire.md) | Adding any component — deciding whether it's `@service`/`@repository`/`@provider`/`@client` or built explicitly and `register_instance`d (async resource, config, test double) |
| Repositories | [resources/repositories.md](resources/repositories.md) | Adding or changing a data-access class, pywire or not |
| Services | [resources/services.md](resources/services.md) | Adding or changing an application-logic class, pywire or not |
| DTOs (request/model/entity round trip) | [resources/dtos.md](resources/dtos.md) | Adding a new endpoint, entity, model, or schema, or wiring a router to a service |
| Mappers | [resources/mappers.md](resources/mappers.md) | Adding a translation between two model tiers |
| Routers | [resources/routers.md](resources/routers.md) | Adding or changing an API endpoint |
| Clients | [resources/clients.md](resources/clients.md) | Adding a wrapper around a third-party/external system |
| Providers | [resources/providers.md](resources/providers.md) | Adding a component that supplies a local resource (files, ids, clock) rather than wrapping a third-party system |
| App (composition root) | [resources/app.md](resources/app.md) | Writing or changing `app.py` — config loading order, lifespan, router/handler registration |
| Database setup | [resources/database.md](resources/database.md) | Adding a schema change, or setting up local Postgres via Docker |
| Logging | [resources/logging.md](resources/logging.md) | Adding a log line anywhere, or setting up logging for a new project |
| Exceptions | [resources/exceptions.md](resources/exceptions.md) | A repository/service needs to signal a failure to the API layer |
| Config | [resources/config.md](resources/config.md) | Adding a new settings class, or a new section to an existing config file |
| Use cases | [resources/use-cases.md](resources/use-cases.md) | Deciding whether a `services/` class should implement `UseCase`/`AsyncUseCase` |
| Testing | [resources/testing.md](resources/testing.md) | Writing tests for any layer — substitution, markers, layout |
| Naming conventions | [resources/naming-conventions.md](resources/naming-conventions.md) | Naming a new class in `services/`, `entities/`, or `enums/` |
