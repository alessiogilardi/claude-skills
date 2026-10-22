# Agent Config

## What it is, and why it's never optional

An agent's prompts — `system` and `user` (a template, see
[prompt-and-content.md](prompt-and-content.md)'s "Templating") — are
**always** loaded from a per-agent config file, at every weight `SKILL.md`'s
"Complexity" section describes. This is the one piece of the full structure
that a minimal agent does not get to drop: prompts are content an agent's
author edits directly, not a Python string constant buried in the class
that writes the call — a config file is what makes them editable,
diffable, and reviewable on their own, independent of the code around
them. Never hardcode a prompt as a class attribute or inline string,
even for a single-call-site agent.

`model_name` and `temperature`, by contrast, are genuinely optional
fields: a minimal agent with one caller and no reason to choose its own
model can leave them unset and defer to whatever model its underlying
client already talks to (see [base-agent.md](base-agent.md)'s minimal
shape); a full-structure agent sets them to pick its own model
independent of any other agent sharing the same provider.

```python
class AgentConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    system: str            # system prompt — always required
    user: str              # user prompt template — always required
    model_name: str | None = None    # unset: defer to the client's own default
    temperature: float | None = None # unset: defer to the client's own default
```

`extra="forbid"`: a typo'd key in the config file fails loudly at load
time instead of being silently ignored.

It explicitly does **not** include the provider — API key, base URL,
which backend. That's shared infrastructure, injected from outside, the
same for every agent that happens to use it. See
[provider.md](provider.md) — that split itself (a dedicated `Provider`
object, injected) is what's optional for a minimal agent, not the
config file's existence.

## One subclass per agent

`AgentConfig` is the base, never registered or injected directly. Each
agent declares its own subclass (`TranslateAgentConfig(AgentConfig)`),
usually with an empty body — the distinct type is the point, not new
fields — and autowires exactly that type. See
[base-agent.md](base-agent.md)'s "One config type per agent" for why a
single shared `AgentConfig` hands every agent the same prompts. A
subclass may still add agent-specific fields (a `max_items` bound, an
extra template) when one agent needs them; the rest stay on the base.

## Loading

One config file per agent, loaded at the composition root through the
project's one generic YAML-loading mechanism (an
`AgentConfig.from_yaml(path) -> Self` classmethod, or a shared file
repository) — never a bespoke loader per agent, and never skipped because
the agent "only has one caller" — that argument applies to the
provider/tracker collaborators, not to where the prompts themselves live.
Each file is loaded into its agent's own subclass and registered under
that type:

```python
container.register_instance(
    TranslateAgentConfig.from_yaml(Path("configs/agents/translate_agent.yaml")),
    as_type=TranslateAgentConfig,
)
```

The file itself lives at `configs/agents/<agent_name>.yaml` — top-level,
a sibling of `src/`, never inside `src/<app>/agents/configs/` or
`commons/ai/agents/configs/`. Non-code assets never live inside
`src/`: a YAML prompt file is data an agent's
author edits, not packaged code, and it stays out of `src/` for the same
reason `db/*.sql` and `configs/app_config.yaml` do.

## Adding a new field

Document it even when the type looks self-explanatory — this file is
user-facing, edited by whoever writes prompts, and the description is
the only inline documentation they see. Add a validation bound wherever
the underlying API has one (a temperature range, a token ceiling)
instead of letting an out-of-range value reach the provider as an opaque
runtime error.
