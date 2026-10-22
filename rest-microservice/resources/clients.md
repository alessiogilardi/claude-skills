# Clients

## What a client is

A client is the Frameworks & Drivers ring's thin wrapper around a
third-party or external system — a database driver, an HTTP SDK. It stays
close to that system's own vocabulary and shape; it does **not** translate
anything into a business-meaningful shape — that's the repository's job
(see [repositories.md](repositories.md)) or the service's. See
[providers.md](providers.md) for the client-vs-provider line: a client
wraps something that lives outside the system, owned by someone else; a
provider supplies something already local to this environment.

**Exception — an LLM provider's API is not just another client.** The call
may still go through a plain client underneath, but the call site that uses
it is a dedicated agent component (system prompt + typed request/response),
never a service or repository calling the client's `complete(...)` inline.
If an LLM-agent skill is available in the session (e.g. `llm-agents`), load
it before writing that part — it owns those conventions, which this file
does not cover.

- **Scope**: default to `commons/` — a client is almost always generic and
  table/domain-agnostic by construction (`PostgresClient` doesn't know what
  tables exist, an HTTP SDK wrapper doesn't know which endpoint's data it's
  fetching for). Only put one under `<app>/clients` when the integration is
  genuinely one-off to that single app and will never be shared — the
  exception, not the default.
- **Placement inside `commons/`**: flat `commons/clients/*` for a
  single-role, domain-agnostic client (`PostgresClient`); nested under
  `commons/<domain>/clients/` when the client is one role of a multi-role
  domain package (e.g. `commons/file_system/clients/`) — see SKILL.md's
  "`commons/` layout: package by domain, not by role".
- **No business logic**: a client exposes the third-party system's own
  operations (or a thin, still-generic subset of them). Nothing about
  which caller is using it, or what the data means to them, belongs here.

## Error propagation

A client lets the third-party's own errors propagate unchanged
(`psycopg.Error`, an SDK's own exception type, an `httpx.HTTPStatusError`)
— never catches, never wraps into a domain exception. Same rule as a
repository (see [exceptions.md](exceptions.md)): the client is the layer
actually touching the third party, so it's the one with nothing useful to
add by catching here.

## Method naming — generic on purpose, unlike a repository

[repositories.md](repositories.md) bans generic CRUD names
(`get`/`create`/`update`/`delete`) because a repository's method must
reveal what its specific caller actually needs (the Gateway/ISP argument).
A client is the opposite case, for the same underlying reason: it's a
thin, low-ceremony adapter with no specific caller in mind, so its methods
stay close to the technology's own vocabulary (`fetch`, `execute`,
`upload`, `send`) — same relationship as
[routers.md](routers.md)'s HTTP-verb note. The repository built on top of
the client is where the intention-revealing name belongs.

## Async lifecycle and dependency wiring

Same rules as everywhere else in this skill:

- If the client owns an inherently-async resource (a connection pool, an
  async HTTP client session), it is **not** pywire-decorated — built,
  opened, and closed explicitly by the composition root, then
  `register_instance`d (see [pywire.md](pywire.md) /
  [app.md](app.md)). `PostgresClient` is the example already in this
  skill.
- If construction/teardown is synchronous, a client can be a normal
  `@client` + `Autowired[T]` consumer, same as any other pywire component.
- Same project-wide pywire-or-not split as every other component (see
  [repositories.md](repositories.md)) applies to clients too.

## Who consumes a client

Only a repository or a provider ever gets a client `Autowired` (or
constructor-injected) into it — a service never depends on a client
directly (see [services.md](services.md): a service always goes through a
repository).
