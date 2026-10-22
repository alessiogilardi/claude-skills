# LLM Provider

## What it is

The provider is the low-level adapter to wherever the LLM actually
runs: API key, base URL, which backend. It is infrastructure — shared
across every agent that talks to the same backend, environment-
dependent, unrelated to any single agent's prompts or sampling
parameters (see [agent-config.md](agent-config.md) for that boundary).

## Root config, not per-agent

One root, self-loading settings object (a `pydantic-settings` class
layering YAML and env vars, like every other root config) holds the
provider's credentials and backend choice, loaded once at the
composition root — never inside an agent's own config or constructor.

Self-loading only gets you as far as *settings*: `provider_config.api_key`/
`.base_url` as plain data. It does not get you a `Provider` — that's a
different object, `pydantic_ai`'s own (`OpenRouterProvider`, say), the
thing `pydantic_ai.Agent`/`Model` actually talk to, built by calling
*its* constructor with those settings. pywire can auto-construct any of
the project's own `@component` classes because they declare their
dependencies as `Autowired` fields for the container to resolve — a
third-party class has none of those annotations, so nothing in the
container can build it on its own; something first-party has to bridge
the two explicitly.

## Built once, injected everywhere

That bridge is one plain function — `build_llm_provider(provider_config)
-> Provider` — the one place `provider_config`'s settings turn into an
actual `OpenRouterProvider(...)` instance. Same idea as
a plain LLM client building `AsyncOpenAI(...)` from its own config in its
`__init__`; the
difference is `Provider` needs no first-party class wrapped around it —
there's nothing to add on top of the third-party object itself, so a
plain function is leaner than a wrapper `@component` would be. Built
once and registered eagerly at the composition root, the same as
each agent's own `AgentConfig` subclass:

```python
container.register_instance(build_llm_provider(provider_config), as_type=Provider)
```

Every agent that needs it declares `provider: Autowired[Provider]` (see
[pydantic-ai.md](pydantic-ai.md)'s "Construction") and gets the *same*
resolved instance — pywire's container caches it as a singleton, the
same way it does for every other injected field. Unlike an agent's
config, sharing is the point here: one provider type, one instance, every
agent.

An agent never constructs its own provider — it only ever receives one.
If a future project genuinely needs different agents on different
backends, that's still one config with a mapping in it and one factory
call per backend at the composition root — not a provider-building
responsibility handed to each agent.

## Backend-specific behavior stays behind one switch

Different backends can need different request settings (a
usage-reporting flag, a model-name format quirk). Keep that branching in
one place — a single check on the provider's concrete type, used to
pick request settings — rather than spreading backend conditionals
through an agent's other methods.
