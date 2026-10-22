---
name: llm-agents
description: Use when writing or extending Python code that calls an LLM — defines agent structure, provider wiring, behavior config, prompt/content handling, and call tracking conventions.
---

# LLM Agent Conventions

Conventions for Python code that calls an LLM: a typed `BaseAgent`
spine, `pydantic_ai` as the default framework once a full agent is needed,
Pydantic v2 for config and I/O. Domain-agnostic: every name below is a
placeholder.

Code samples use pywire field injection (`Autowired[T]`); in a project
without pywire, the same dependencies become explicit `__init__`
parameters. The layout follows the `rest-microservice` skill's conventions
(`src/{<app>,domain,commons}`, non-code assets outside `src/`) — load that
skill too when the agent lives inside a REST microservice.

## The one constant: every LLM call is encapsulated by a `BaseAgent`

Regardless of how much infrastructure the rest of this skill ends up
pulling in (see "Complexity" below), an LLM call is never made inline from
a service or repository — it always goes through a small
`BaseAgent[T_In, T_Out, T_Config]` subclass: a system prompt, a way to
render a user prompt from `T_In`, and a way to produce `T_Out` from the
model's reply. `T_Config` is the agent's own `AgentConfig` subclass — one
per agent, so a DI container never hands two agents the same prompts.
This is the one thing that doesn't scale down — [base-agent.md](resources/base-agent.md)
is the one class every weight shares, plus its minimal (plain-client)
weight; [pydantic-ai.md](resources/pydantic-ai.md) covers the
`pydantic_ai`-backed one.

## How to use this skill

- **First**, read "Complexity" below — it decides how much of the rest of
  this skill a given `BaseAgent` actually needs.
- Writing a new agent, light or heavy? [resources/base-agent.md](resources/base-agent.md).
- Going `pydantic_ai` for tool calls, multi-turn state, or a retrying
  output validator? [resources/pydantic-ai.md](resources/pydantic-ai.md).
- Its prompts, model choice, sampling params? [resources/agent-config.md](resources/agent-config.md).
- Which backend it talks to (API key, base URL, OpenRouter vs. a local
  server)? [resources/provider.md](resources/provider.md).
- Giving it access to an image, a document, or a lookup?
  [resources/prompt-and-content.md](resources/prompt-and-content.md).
- Tracking cost/latency, or adding a tracking backend?
  [resources/observability.md](resources/observability.md).

## Complexity: how much structure a `BaseAgent` actually needs

Not every `BaseAgent` needs the full stack this skill can build. Two
genuinely different situations, don't default to the heavier one:

- **A single-shot, single-purpose call** — one prompt (or a couple of
  closely related ones), no tool calls the model itself decides to invoke,
  no multi-turn conversation state, one call site. This is the common case
  for a feature that happens to use an LLM for one step (summarize this,
  answer this question from this context) rather than being an agent in
  its own right. Here, `BaseAgent` still exists and its
  [agent-config.md](resources/agent-config.md) file (`system`/`user`
  prompt) is still mandatory — that never drops out, at any weight. What
  *does* drop out: it wraps a plain client — `commons/clients/*` or an
  app-specific one — instead of
  the agent-framework stack the full shape reaches for, it takes no
  tracker, and `model_name`/`temperature` in its config can stay unset,
  deferring to whatever model the client already talks to. Keep the API
  key/base URL in an ordinary settings object as always (never
  hardcoded) — the dedicated `Provider` object is what's optional here,
  not the prompt config. See [base-agent.md](resources/base-agent.md)'s
  minimal shape.
- **A genuine agent** — tool calls the model itself decides to invoke,
  multi-turn conversation state, several interchangeable prompts/models
  sharing one call pattern (retry, model resolution, tracking), or a real
  need to track cost/latency across many call sites. This is where a
  dedicated `Provider`, a per-agent `model_name`/`temperature`, and
  observability earn their cost. Reach for them once one of these is
  real, not speculatively. `pydantic_ai` is this skill's *default*
  framework for that stack — used unless the task names a different one
  — not a hard requirement; see [pydantic-ai.md](resources/pydantic-ai.md)
  for how it fills in `BaseAgent`'s two seams, and how to swap it for
  another framework.

Regardless of which one, the *shape* stays: a `BaseAgent[T_In, T_Out, T_Config]`
subclass, never an inline SDK call scattered across a service. Promote a
minimal agent to the full structure the moment a second prompt/model needs
to share its call pattern, or tool calls/multi-turn state show up — structure is pulled in by a real
need, never added ahead of it.

## Package layout

Each concern below is its own domain package under `commons/ai/`, with
architectural roles nested inside it — package by domain, not by
role. A
minimal agent (see "Complexity") needs `commons/ai/agents/` (or
`<app>/agents/` when the agent is specific to one app) *and* its own
prompt file — the prompt file is not optional, only
`commons/ai/observability/` is, for the full structure.

The prompt file itself is **not** Python and does **not** live under
`src/` alongside the agent class — non-code assets never live inside
`src/`, so a prompt can change without touching packaged code. It lives in
the top-level
`configs/agents/` directory, a sibling of `src/`:
`configs/agents/<agent_name>.yaml`, never `commons/ai/agents/configs/*.yaml`
or `<app>/agents/configs/*.yaml`.

| Package | Role |
|---|---|
| `commons/ai/agents/` | The agent class(es) |
| `configs/agents/` | Per-agent prompts (YAML, always) + model choice (full structure only) — top-level, sibling of `src/`, never nested inside a package |
| `commons/ai/observability/` | Call tracking: ports, adapters, persistence (full structure only) |

An agent's own `T_In`/`T_Out` follow the same weight axis as everything
else here: inline in the agent's file while it's a single-file agent, or
in a sibling `<agent_name>/schemas/` sub-package once the agent grows
into its own package — never a shared `agents/schemas/` for every agent.
See [base-agent.md](resources/base-agent.md)'s "Where `T_In`/`T_Out`
live".

## Core principles

- **Every LLM call goes through a `BaseAgent`, minimal or full.** See
  "The one constant" above and [base-agent.md](resources/base-agent.md).
- **Optional collaborators default to a null object.** A dependency an
  agent doesn't strictly need for every call (a tracker, anything else
  added later) is normalized once, in the constructor, to a working
  default — never `None`-checked at each call site. Only relevant once
  such a collaborator actually exists — a minimal agent with no tracker
  simply has nothing to normalize. See [base-agent.md](resources/base-agent.md).
- **An agent never performs I/O to resolve its own content.** External
  content (a file, an image, a lookup) either arrives already resolved
  on the request, or — when the model itself must decide at runtime
  what to fetch — is exposed as an explicit, LLM-visible tool. Never a
  hidden read performed as a side effect of building the prompt. Applies
  at every weight. See [prompt-and-content.md](resources/prompt-and-content.md).
- **An agent's prompts always live in a config file, never a hardcoded
  string.** `system`/`user` in [agent-config.md](resources/agent-config.md)
  — this is the one part of the full structure that a minimal agent does
  not get to drop, at any weight.
- **Behavior config and infrastructure config are two different roots —
  once there's a reason to split them.** Model choice and sampling
  parameters (also in `agent-config.md`, but genuinely optional there) are
  versioned data owned by the agent; the provider it calls through
  (credentials, backend, base URL) is shared infrastructure. For a
  full-structure agent, never merge the two — see
  [agent-config.md](resources/agent-config.md) and
  [provider.md](resources/provider.md). For a minimal agent, a dedicated
  `Provider` object is optional (the client's own settings object is
  enough) until a second caller needs a different backend.

## Resources

| Topic | File | Read when |
|---|---|---|
| Base agent | [resources/base-agent.md](resources/base-agent.md) | Writing a new agent class, any weight — the shared spine and its minimal (plain-client) weight |
| `pydantic_ai` weight | [resources/pydantic-ai.md](resources/pydantic-ai.md) | Filling in `_run`/`_register_output_validator` with `pydantic_ai` — tool calls, multi-turn state, a retrying output validator |
| Agent config | [resources/agent-config.md](resources/agent-config.md) | Any new agent, minimal or full — its `system`/`user` prompt file is mandatory either way |
| Provider | [resources/provider.md](resources/provider.md) | Deciding how a full-structure agent's backend/credentials get built and injected |
| Prompt and content | [resources/prompt-and-content.md](resources/prompt-and-content.md) | Templating a prompt, attaching an image/file, letting the model fetch something at runtime |
| Observability | [resources/observability.md](resources/observability.md) | Tracking cost/tokens/latency, adding a tracking backend, wiring it at the composition root |
