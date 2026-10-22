# Routers

## Thin controller, always

A router function does exactly four things: takes a service via
`Autowired[XService]` in its signature, maps the (already-validated) request
schema to the internal business model via a mapper, calls the service with
that model, hands the result to a mapper, returns the mapped response — see
[dtos.md](dtos.md) for the full request → model → response/entity round
trip this is one half of. No business logic, no `try`/`except`, no explicit
status codes — a router never catches a domain exception or sets a status
code itself (see [exceptions.md](exceptions.md); that's the exception
handler's job, registered once on the app, not per-route).

```python
@router.get("/health", response_model=HealthResponse)
async def get_health(service: Autowired[HealthCheckService]) -> HealthResponse:
    status = await service(None)
    return HealthMapper.from_status_to_response(status)
```

A route with a request body follows the same shape, with the extra mapping
step at the front:

```python
@router.post("/orders", response_model=PlaceOrderResponse)
async def place_order(
    request: PlaceOrderRequest, service: Autowired[PlaceOrderService]
) -> PlaceOrderResponse:
    placement = order_mapper.from_request_to_model(request)
    order = await service(placement)
    return order_mapper.from_model_to_response(order)
```

## Dependency scope

A router depends only on `services` — never on a repository, never on an
infra client directly. Bypassing the service layer to call a repository
from a router breaks the ring boundary the same way a service calling
another service does (see [services.md](services.md)) — don't.

## HTTP verbs vs. internal method names — not the same rule

[repositories.md](repositories.md) says a repository/service method should
never be named with a generic CRUD verb (`get`/`create`/`update`/`delete`)
— name it for what it actually does. That rule is about internal method
names, where a generic name hides intent from the one caller that reads
it. It does not apply to the HTTP verb an endpoint is bound to: `GET`,
`POST`, `PUT`, `PATCH`, `DELETE` are the external, standard contract every
HTTP client already understands — using them semantically correctly is
the *correct* choice here, not the anti-pattern the internal-naming rule
warns about.

## Naming and file layout

- One router module per feature/resource (`routers/health.py`), mounted
  once via `app.include_router(...)` in `app.py`'s `create_app` (see
  [app.md](app.md)).
- Route function named for the action (`get_health`, not `health` or
  `handle_health`).
- `response_model=XResponse` always explicit on the route decorator — the
  return type annotation alone is not enough for FastAPI's response
  filtering/OpenAPI schema.
- Wire schemas use `*Request`/`*Response` suffixes (see
  [naming-conventions.md](naming-conventions.md)).

## Schemas: one file per endpoint, matching the router

`api/schemas/<name>.py` mirrors `api/routers/<name>.py` by name — every
wire type for that endpoint (its `*Request`, if it has a body, and its
`*Response`) lives together in that one file. Same one-file-per-scope
instinct as routers, repositories, and mappers.

```
api/
├── routers/health.py     # get_health
└── schemas/health.py     # HealthResponse (no request body on this one)
```

**Exception**: a schema shared by *every* endpoint — `ApiErrorResponse`,
returned by every exception handler — lives in its own file
(`schemas/api_error.py`), not inside any single endpoint's file. It isn't
scoped to one feature.

**Suffix is mandatory, no exceptions**: every request schema ends in
`Request`, every response schema ends in `Response` — always, even when
an endpoint's request and response happen to carry identical fields.
Never share one class for both directions just because the shape matches
today; they change for different reasons; give each its own name.

## Validation is two different things

FastAPI/Pydantic validates the request schema automatically (types,
required fields, format) before the route function body ever runs — no
code needed for this, and a failure here is a `422` FastAPI produces on
its own. This is not the same thing as domain validation (a business rule
a value must satisfy beyond its shape) — that happens inside a service,
and surfaces through the domain-exception path in
[exceptions.md](exceptions.md), not through anything the router does.
