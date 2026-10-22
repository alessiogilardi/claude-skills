# Exceptions

**Optional for a small or fast-moving project** — see `SKILL.md`'s
"Complexity: what can be dropped" section before scaffolding this tier.

## What lives in `<app>/exceptions/`

A small domain-exception hierarchy, scoped to this app — not shared in
`commons/` unless a real cross-cutting need for it shows up (pull-based,
same philosophy as `domain/entities`). Each exception represents one
business-meaningful failure the API needs to communicate distinctly, not
a generic wrapper around every possible infra error.

No shared base class by default: `DatabaseUnavailableError(Exception)` is
a direct `Exception` subclass today, not a subclass of some invented
`AppError`. Introduce a common base only when two real exceptions need to
share actual behavior — not speculatively, before that need exists.

**When it's worth it — two real shapes, both verified against how FastAPI
actually dispatches handlers.** Starlette (`_lookup_exception_handler`)
walks `type(exc).__mro__` to find a handler — registering one on a base
class catches every subclass that doesn't have a more specific handler of
its own. That's the concrete payoff a shared base buys you:

1. **A family of sibling errors that all map to the same status.** A
   group of validation failures that should all become `422` with the
   same response shape:

   ```python
   class ValidationError(Exception):
       """Base for every request-validation failure in this app."""

       def __init__(self, message: str, *, field: str) -> None:
           super().__init__(message)
           self.field = field

   class MissingFieldError(ValidationError): ...
   class InvalidFormatError(ValidationError): ...
   ```

   `exception_handlers.py` then registers **one** handler on
   `ValidationError` — `MissingFieldError` and `InvalidFormatError` reach
   it automatically via the MRO walk, no per-leaf registration needed.

2. **An app-wide root, to separate anticipated failures from real bugs.**
   Every domain exception in this app extends one root
   (`<App>Error(Exception)`), so a catch-all fallback handler can
   register on `Exception` for genuinely unexpected failures (log at
   `ERROR`, generic `500`) while every deliberately-modeled failure — with
   its own specific handler and status — is caught first by the MRO walk
   before ever reaching that fallback. This is worth it once an app has
   enough domain exceptions that "did we anticipate this, or is it a bug"
   is a real question worth answering structurally, not from a handful of
   independent `Exception` subclasses.

Neither shape is the default — both are added the moment their specific
need (a shared-status family, or a real fallback-vs-anticipated split)
actually shows up, same pull-based spirit as everything else in this
skill.

**Suffix**: `*Error`, not `*Exception` — matches the existing
`DatabaseUnavailableError`.

## Where translation happens

- **Repository**: lets infra errors propagate unchanged (`psycopg.Error`,
  a file-IO error, ...). Never catches, never wraps (see
  [repositories.md](repositories.md)).
- **Service**: the only layer that catches an infra error and re-raises it
  as a domain exception — this is the translation seam (see
  [services.md](services.md)).
- **Router**: never catches anything, never sets a status code. It calls
  the service and lets a domain exception rise straight to the exception
  handler.

## `api/exception_handlers.py` — the single place a domain exception becomes an HTTP status

One file, one small handler function per domain exception (or per group
of exceptions that share a status), all registered once via
`register_exception_handlers(app)`, called from the app factory
(`create_app`). The response body is always `ApiErrorResponse(detail:
str)` — the same wire shape for every error, never leaking internals
(stack traces, ids not meant for the client) beyond what's deliberately
put in `detail`.

```python
"""The single place a domain exception becomes an HTTP status."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from myapp.exceptions import DatabaseUnavailableError

from .schemas import ApiErrorResponse

logger = logging.getLogger(__name__)


async def _service_unavailable(request: Request, exc: Exception) -> JSONResponse:
    """Renders a transient dependency failure as a 503 with its own message."""
    logger.warning("Resolving %r to 503: %s", type(exc).__name__, exc)
    return JSONResponse(
        status_code=HTTPStatus.SERVICE_UNAVAILABLE,
        content=ApiErrorResponse(detail=str(exc)).model_dump(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers every domain-exception -> status mapping on `app`.

    Routers therefore carry no try/except and no status codes: they call a
    service, which raises a domain error, which lands here.
    """
    app.add_exception_handler(DatabaseUnavailableError, _service_unavailable)
```

## Rules

- Routers carry no `try`/`except` and no explicit status codes — ever.
- Log at the point of translation into an HTTP response (the handler), not
  earlier — that's the one place that has both the exception and the
  status it's about to become.
