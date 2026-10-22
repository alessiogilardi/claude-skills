# Mappers

**Optional for a small or fast-moving project** — see `SKILL.md`'s
"Complexity: what can be dropped" section before scaffolding this tier.

## What a mapper is

A mapper is the Interface Adapters ring's pure, stateless translation
between two of the three model tiers (see
[dtos.md](dtos.md) for the full request → model → response/entity round
trip: `<app>/api/schemas` ↔ `<app>/models` ↔ `domain/entities`). It is not a
pywire component — no decorator, nothing
autowired into it, nothing autowires it. It contains no business logic
beyond field mapping and trivial derived values (a bool turned into a
status string, for instance); anything more belongs in the service that
calls it.

## Shape: two valid conventions — pick once per project, then stay consistent

Two shapes are both acceptable; which one a project uses is a **project-wide
decision**, made once, the same way the pywire-or-not choice is (see
[pywire.md](pywire.md)) — never mixed file-by-file within one project.

**Free functions per mapping** (module-level) — the more idiomatic modern
Python default; the general class-vs-function rule says a class is
justified when it receives an injected config/dependency, and a mapper
receives nothing injected. The module itself is already the namespace:

```python
# health_mapper.py
def from_status_to_response(status: HealthStatus) -> HealthResponse:
    return HealthResponse(
        status=status.status,
        database="connected" if status.database_connected else "disconnected",
    )
```

**Callers always reference the function through its module, never as a bare
name** — import the submodule, not the function:

```python
# WRONG — bare function import, the call site doesn't say which mapper this is
from myapp.mappers.health_mapper import from_status_to_response
...
return from_status_to_response(status)

# RIGHT — qualified by module name at the call site
from myapp.mappers import health_mapper
...
return health_mapper.from_status_to_response(status)
```

This is a deliberate, mapper-specific exception to
the usual "prefer `__init__.py` re-exports" import default: a
mapper package's `__init__.py` should not re-export the individual
`from_X_to_Y` functions, precisely so nothing tempts a bare import. The
qualified call reads exactly like the class convention's
`HealthMapper.from_status_to_response(...)` — self-documenting about which
mapper/feature is being invoked — without paying for a class, and it avoids
same-named functions from different mapper modules (`from_entity_to_response`
in two different files, say) colliding once imported bare into the same
module.

**A class of `@staticmethod`s** — e.g.
`HealthMapper.from_status_to_response`. This is a declared
exception to the class-vs-function rule, not an oversight: the class
exists purely to group every `from_X_to_Y` translation for one
feature/aggregate under one discoverable, importable name — never for
state or DI. Worth it when a feature accumulates several related mappings
and grouping them under one name reads better than several free functions
imported individually.

```python
class HealthMapper:
    @staticmethod
    def from_status_to_response(status: HealthStatus) -> HealthResponse:
        return HealthResponse(
            status=status.status,
            database="connected" if status.database_connected else "disconnected",
        )
```

**Deciding which one to use**: if `<app>/mappers/` already has mapper code
in the project, follow whatever convention is already there — don't
introduce the other style alongside it. If this is the first mapper in a
project (new project, or the first one being added to an existing
project), ask the user which convention to adopt before writing it; that
choice then holds for the rest of the project.

## Naming and scope

- One mapper module (and, if using the class convention, one mapper class)
  per feature/aggregate (`health_mapper.py`, `HealthMapper`) — not one
  catch-all mapper for the whole app, same "one per scope" instinct as
  [repositories.md](repositories.md).
- Each function/method: `from_<source>_to_<destination>`, where
  source/destination are the two DTOs' role names. Mapping can go either
  direction along the entity/model/schema chain — read path
  (`entity → model → schema`) and write path (`schema → model → entity`)
  both belong in the same module/class when they serve the same feature;
  name each one for its actual direction, don't force one canonical
  direction.
- No state either way: a free function has none by construction; the class
  convention has no `__init__` and is never instantiated — every method is
  `@staticmethod`.

## Rules

- A router or service calls the mapper; the conversion is never
  reimplemented inline in either of them (already stated in
  [dtos.md](dtos.md) — restated here as the mapper's own responsibility, not
  just the caller's).
- Under the free-functions convention, every call site is qualified by
  module name (`document_mapper.from_entity_to_response(...)`) — never a bare
  `from_entity_to_response(...)` reached via a direct function import. See
  "Free functions per mapping" above.
