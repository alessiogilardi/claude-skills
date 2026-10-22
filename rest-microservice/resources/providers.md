# Providers

## What a provider is

`<app>/providers` sits in the Frameworks & Drivers ring, same as
`commons/clients/*`, but answers a different question than a client does.
Neither pywire nor Clean Architecture define this term — pywire's
`@provider` is a bare alias of the same `component` decorator `@service`,
`@repository`, and `@client` also are
(`pywire/aliases.py`: `client = component`, `service = component`,
`provider = component`, `repository = component` — pywire draws zero
distinction between them), and "Provider" doesn't appear as an
architectural role anywhere in Robert Martin's book. The distinction
below is this skill's own convention, not inherited from either
source.

- **Client** (`commons/clients/*`, or an app-specific client): wraps an
  **external, third-party system** — a database, an HTTP API, an SDK.
  What makes it a client is *where the thing lives* (across a network
  boundary, owned by someone else), not how complex the wrapper is. An
  embeddings-API client is still a client even when it's the most
  involved component in the app — complexity doesn't reclassify it.
- **Provider**: supplies a resource that's local to this environment —
  reading image files from disk and handing them to a caller, generating
  an id, reading the system clock. Still Frameworks & Drivers (a
  technical/environmental concern, not business logic), but the boundary
  it crosses is local I/O or the runtime environment, not a network call
  to an external system.

## A provider — or any component — needs a scope wider than one wrapped call

The bullets above name categories of concern ("generating an id", "reading
the system clock") a provider can cover — not a mandate to turn every such
call into a component. Before creating a provider (or a client, or any other
pywire component), check it actually earns the indirection: injected config,
meaningful state, or a real substitution need in tests. A class whose only
job is forwarding one method's arguments straight through to a single
stdlib/library call, with nothing configured and nothing a test would
plausibly want to fake, doesn't clear that bar — it's a wrapper, not a
component, and `Autowired`-ing it back out buys nothing over calling the
underlying function inline where it's needed. This is the same
class-vs-function test that applies to the codebase in
general (see [mappers.md](mappers.md)'s reference to it); it applies here
just as much as anywhere else.

Promote it to a real provider/client once it actually grows a reason to
(config that varies by environment, state or logic worth isolating) — same
pull-based spirit as `domain/entities` and `commons/use_cases` elsewhere in
this skill.

## Example

```python
@provider
class LocalImageProvider:
    """Reads image files from a local directory and hands them to the caller."""

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir

    def read(self, file_name: str) -> bytes:
        return (self._base_dir / file_name).read_bytes()
```

Same project-wide pywire-or-not split as every other component applies
here too (see [pywire.md](pywire.md) / [repositories.md](repositories.md))
— `Autowired[T]` fields when the project uses pywire, explicit `__init__`
parameters when it doesn't.

## Rule of thumb

"Does this wrap something that lives outside our system, owned by someone
else?" — yes: client. "Does this read or generate something already local
to this process/machine/environment?" — yes: provider. Neither — it's
probably a repository (business-shaped persistence, see
[repositories.md](repositories.md)) or doesn't need to be a pywire
component at all.
