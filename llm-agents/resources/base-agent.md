# Base Agent

One spine, one seam — `BaseAgent` is the same class at every weight;
`_run`/`_register_output_validator` are the only two methods a weight
overrides. Pick how they're implemented per `BaseAgent` using `SKILL.md`'s
"Complexity" section, not once for the whole project.

## The constant shape

`BaseAgent[T_In, T_Out, T_Config]` renders the request into a user prompt, hands it
to `_run` to actually reach the LLM, parses the reply into `T_Out`, and
optionally runs it past registered validators. A service or repository
never calls an LLM SDK/client inline — it always goes through one of
these, and its prompts always come from an
[agent-config.md](agent-config.md) file, never a hardcoded string.

```python
class BaseAgent[T_In, T_Out, T_Config: AgentConfig]:
    """Renders the prompt, calls `_run`, parses and validates the reply.

    `_run`/`_register_output_validator` are the two seams a weight fills
    in — everything else here is identical regardless of what's behind
    them.
    """

    output_type: type[T_Out] = str  # type: ignore[assignment]  # override when T_Out isn't str

    config: T_Config  # declared, not injected: each concrete agent narrows it to Autowired[...]

    def __init__(self) -> None:
        self._renderer = PromptRenderer(self.config.user)

    async def run(self, request: T_In) -> T_Out:
        """Renders `request` into the user prompt, calls `_run`, parses the reply."""
        prompt = self._renderer.render(request)
        raw = await self._run(prompt)
        return self._parse_output(raw)

    async def _run(self, user_prompt: str) -> Any:
        """Calls the LLM and returns its raw reply. Weight-specific, always overridden."""
        raise NotImplementedError

    def _parse_output(self, raw: Any) -> T_Out:
        """Identity by default; override together with `output_type` otherwise."""
        return cast(T_Out, raw)

    def _register_output_validator(self, validator: Callable[[T_Out], bool]) -> None:
        """Registers `validator`, checked against every `run()` result. Weight-specific."""
        raise NotImplementedError

    def output_validator(self) -> Callable[[Callable[[T_Out], bool]], Callable[[T_Out], bool]]:
        """Decorator for registering an output validator function."""

        def decorator(validator: Callable[[T_Out], bool]) -> Callable[[T_Out], bool]:
            self._register_output_validator(validator)
            return validator

        return decorator

    async def __call__(self, request: T_In) -> T_Out:
        """Alias for `run`, so an agent can be called like a plain function."""
        return await self.run(request)
```

`config` is the only field every weight needs — the minimal weight below
adds its own `client: Autowired[LlmClient]`; the full weight adds
`provider`/`tracker` instead (see [pydantic-ai.md](pydantic-ai.md)).

## One config type per agent

Every concrete agent gets its own `AgentConfig` subclass and declares
`config: Autowired[<Its>AgentConfig]`, passing that same subclass as
`T_Config`. The spine never autowires `AgentConfig` itself: a DI container
resolves by type, so one registered `AgentConfig` would be handed to
*every* agent — the second agent added to a project would silently run
with the first one's prompts. A distinct type per agent makes each
registration unambiguous (see [agent-config.md](agent-config.md)'s
"Loading").

`T_Config` is what keeps this type-safe. Narrowing a plain
`config: AgentConfig` to `Autowired[TranslateAgentConfig]` in a subclass is
rejected by pyright (`reportIncompatibleVariableOverride` — a mutable
attribute's type is invariant); with `config: T_Config` on the spine, the
subclass's annotation is exactly the base's resolved type. pywire walks
the MRO for `Autowired` fields and lets a subclass annotation replace an
inherited one, so the spine's bare `T_Config` annotation is simply
skipped. Forgetting the subclass's `Autowired[...]` line fails loudly —
`__init__` raises `AttributeError` on `self.config` — never silently.
`__init__` reads `self.config.user` to build the renderer once, which
only works when a concrete agent is either resolved through pywire's
container (fields set *before* `__init__` runs) or hand-wired by
constructing it and then re-invoking `__init__()` after setting
`.config` — a bare `Agent(); agent.config = cfg` with no follow-up call
leaves `self._renderer` built from an empty template. Prefer resolving
through the container, in tests too, once an agent needs this.

`_run` returns `Any`, not `T_Out`: the minimal weight's plain client only
ever gives back raw text, and even the full weight's `pydantic_ai` result
needs unwrapping before it's really `T_Out` — `_parse_output` is what
actually promises `T_Out`, `_run` only promises "the LLM's answer,
whatever shape that weight produces it in." `_register_output_validator`
is abstract here on purpose: it validates the *parsed* `T_Out`, and
there's no meaningful default for what happens when a validator fails —
raise, retry, or let the framework retry the LLM call itself, which is
exactly why the full (`pydantic_ai`) weight is usually the one that
actually implements it, delegating to `self._agent.output_validator`
instead of writing that policy itself (see
[pydantic-ai.md](pydantic-ai.md)).

`T_In` is **not** bound to `BaseModel`. A request is usually a small
`BaseModel` (`TranslateRequest`, `SummarizeRequest`), but an agent whose whole
input is one piece of text — nothing to name as separate fields — can fix
`T_In` to `str` directly, no wrapper class required. `PromptRenderer`
handles both: a `BaseModel` contributes its own top-level fields, and
anything else (a plain `str`, an `int`, ...) is exposed as the single
`$value` placeholder — one rendering mechanism either way, always
`string.Template`/`.safe_substitute()`, per
[prompt-and-content.md](prompt-and-content.md)'s "Templating".

## Minimal weight — a plain client, no framework

For a single-shot, single-purpose call (see `SKILL.md`'s "Complexity"): no
`pydantic_ai`, no dedicated `Provider` object, no tracker. A concrete
agent at this weight implements `_run` against a plain `LlmClient` and
gets everything else — `run`, `_parse_output`, `output_validator` — from
the spine unchanged:

```python
class TranslateRequest(BaseModel):
    text: str
    target_language: str


class TranslateAgentConfig(AgentConfig):
    """Prompts for `TranslateAgent`: configs/agents/translate_agent.yaml."""


class TranslateAgent(BaseAgent[TranslateRequest, str, TranslateAgentConfig]):
    """Translates a text into the requested language."""

    config: Autowired[TranslateAgentConfig]
    client: Autowired[LlmClient]

    async def _run(self, user_prompt: str) -> str:
        return await self.client.complete(
            system_prompt=self.config.system, user_prompt=user_prompt
        )

    def _register_output_validator(self, validator: Callable[[str], bool]) -> None:
        raise NotImplementedError(
            "Output validation needs the full (pydantic_ai) weight — see pydantic-ai.md."
        )
```

```yaml
# configs/agents/translate_agent.yaml — top-level, never under src/
system: >
  You are a professional translator. Preserve meaning, tone, and
  formatting; reply with the translation only.
user: |
  Translate the following text into $target_language:

  $text
```

`$target_language`/`$text` are filled from `TranslateRequest`'s own fields by
`PromptRenderer` — `string.Template`/`.safe_substitute()`, flat key →
value, per [prompt-and-content.md](prompt-and-content.md). `_parse_output` stays the
spine's identity default whenever `T_Out` is just the raw text, as above;
it only needs overriding once the reply needs structured parsing (JSON-
mode output validated into a `BaseModel`, for instance — override it and
`output_type` together). `self.client` is any plain client exposing a
`complete(system_prompt, user_prompt) -> str`-shaped method through the
`LlmClient` `Protocol` defined alongside `BaseAgent` — this file has no
opinion on which concrete client that is. `config` is loaded the same way
at either weight — see [agent-config.md](agent-config.md)'s "Loading".

## The full (`pydantic_ai`) weight lives in its own file

Once a `BaseAgent` needs tool calls, multi-turn state, several
interchangeable prompts/models sharing this call pattern, tracked
cost/latency, or output validation that can make the model retry (see
`SKILL.md`'s "Complexity"), `_run`/`_register_output_validator` wrap a
`pydantic_ai.Agent` instead of a plain client. That implementation —
construction, the provider→model switch, tracking — is
[pydantic-ai.md](pydantic-ai.md)'s concern, not this file's: the spine
above is every weight's contract; this file only shows the one weight
simple enough to fit here.

## Where `T_In`/`T_Out` live

Same "don't default to the heavier one" axis as the rest of this file —
decide per agent.

- **Single file, at the minimal weight.** When the agent is lean (see
  "Minimal weight" above), declare `T_In`/`T_Out` and the agent's config
  subclass in the same module as the `BaseAgent` subclass. There is exactly one consumer; a separate file
  buys nothing but an extra import.
- **A `schemas/` sub-package, once the agent graduates to its own
  package.** When an agent's I/O shape grows past one or two flat fields,
  or the agent itself splits across several files, put the agent class in
  `<agent_name>/agent.py` and its request/response models in a sibling
  `<agent_name>/schemas/` sub-package — never inline anymore, and never in
  a project-wide `agents/schemas/` shared by every agent (that's
  package-by-layer one level down, and defeats the point below).

  ```
  agents/
  └── summarizer/
      ├── __init__.py
      ├── agent.py             # class SummarizerAgent(BaseAgent[...])
      ├── config.py            # class SummarizerAgentConfig(AgentConfig)
      └── schemas/
          ├── __init__.py      # re-exports SummarizeRequest, Summary
          ├── summarize_request.py
          └── summary.py
  ```

Why colocate instead of a top-level `<app>/models`: Common Closure
Principle — a change to the agent's prompt/contract and a change to its
own `T_In`/`T_Out` happen for the same reason, at the same time, so they
belong in the same place. `<app>/models` stays what it is in a layered
service (see the `rest-microservice` skill): the request/response types
at the *use-case* boundary — a different, unrelated axis of change from
one agent's own I/O shape.

Why `schemas/`, not `dtos/` or `models/`: `models` is taken (the use-case
boundary, above) and reusing it here for a different boundary would be
confusing. `schemas` matches the existing convention for a boundary-
crossing contract — `<app>/api/schemas` plays the same role at the HTTP
boundary; an agent's `T_In`/`T_Out` plays it at the LLM-call boundary.
`dtos` stays the generic umbrella term (used in doc titles), never an
actual package name.

## Naming

`*Agent` suffix for every concrete subclass, at either weight.
