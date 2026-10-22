# The `pydantic_ai` Weight

How `BaseAgent`'s two seams from [base-agent.md](base-agent.md) — `_run`,
`_register_output_validator` — are filled in once an agent needs
`pydantic_ai`: tool calls, multi-turn state, several prompts/models
sharing one call pattern, or an output validator that can make the model
retry (see `SKILL.md`'s "Complexity"). Two things are deliberately left
out:

- **Observability.** No tracker here at all. Wire one in per
  [observability.md](observability.md) once cost/latency actually need
  tracking — this file is the "just `pydantic_ai`" baseline it builds on.
- **Reading external content.** No file reader, no image-path
  resolution. An agent never does its own I/O to resolve content (see
  [prompt-and-content.md](prompt-and-content.md)) — an image arrives
  pre-resolved on the request (a `BinaryContent`, say), same rule as at
  the minimal weight; this file has nothing extra to say about that.

Class names below (`Agent`, `Model`, `ModelSettings`, `Provider`,
`OpenRouterProvider`, `OpenRouterModel`, `OpenAIChatModel`,
`OpenRouterModelSettings`, `ModelRetry`) all come from `pydantic_ai` and
its `pydantic_ai.models.openrouter`/`pydantic_ai.providers.openrouter`
submodules — check current import paths and signatures against whatever
`pydantic_ai` version is pinned before copying this verbatim.

## Construction

`provider` is an injected **field**, the same convention as `config` on
the spine and every other `Autowired` component — not a constructor
argument:

```python
class SummarizerAgent(BaseAgent[SummarizeRequest, Summary, SummarizerAgentConfig]):
    output_type = Summary

    config: Autowired[SummarizerAgentConfig]
    provider: Autowired[Provider]

    def __init__(self) -> None:
        super().__init__()  # builds self._renderer from self.config, see base-agent.md
        self._agent = Agent(
            self._create_model(),
            output_type=self.output_type,
            system_prompt=self.config.system,
            model_settings=self._create_model_settings(),
        )
```

`super().__init__()` first: the spine's own `__init__` builds
`self._renderer` from `self.config`, which this weight still needs for
`run()`'s prompt rendering — this class only adds what's specific to
`pydantic_ai` on top of it.

## The two seams

```python
async def _run(self, user_prompt: str) -> Any:
    result = await self._agent.run(user_prompt)
    return result.output

def _register_output_validator(self, validator: Callable[[T_Out], bool]) -> None:
    @self._agent.output_validator
    def _validate(output: T_Out) -> T_Out:
        if not validator(output):
            raise ModelRetry(f"Output failed validator {validator.__name__!r}.")
        return output
```

`_run` unwraps `pydantic_ai`'s own result object (`.output`) — the
spine's `_parse_output` stays the identity default here, since
`pydantic_ai` already parsed the reply into `output_type` during
`self._agent.run`. `_register_output_validator` is the concrete answer to
the abstract hook on the spine: it adapts `BaseAgent`'s simple
`Callable[[T_Out], bool]` contract into `pydantic_ai`'s own
retry-on-failure mechanism (`ModelRetry`) — a failed validator here makes
the model try again with feedback, not just raise back to the caller.
This is exactly the case base-agent.md points to when it says a validator
is abstract on the spine because there's no meaningful default: only a
weight backed by a framework capable of retrying the call can honor it
this way.

## Model selection from the provider

Turning `config.model_name` plus the injected `provider` into the
concrete model object `pydantic_ai.Agent` expects is backend-specific —
see [provider.md](provider.md)'s "Backend-specific behavior stays behind
one switch" for the general rule this follows. One concrete realization
of that switch, OpenRouter vs. any other OpenAI-compatible backend:

```python
def _create_model(self) -> Model:
    model_name = self.config.model_name.removeprefix("openrouter/")
    if isinstance(self.provider, OpenRouterProvider):
        return OpenRouterModel(model_name, provider=self.provider)
    return OpenAIChatModel(model_name, provider=self.provider)

def _create_model_settings(self) -> ModelSettings:
    settings: ModelSettings = {"temperature": self.config.temperature}
    if isinstance(self.provider, OpenRouterProvider):
        return OpenRouterModelSettings(**settings, openrouter_usage={"include": True})
    return settings
```

`removeprefix("openrouter/")` matters only if `model_name` is written the
OpenRouter-catalogue way (`openrouter/anthropic/claude-...`) in the YAML
config but `pydantic_ai` wants the bare model id — drop it if this
project's `model_name` convention doesn't need it.

## Escape hatch: the underlying `Agent`

```python
@property
def core_agent(self) -> Agent[Any, T_Out]:
    """The underlying `pydantic_ai.Agent` — for registering a tool, mostly."""
    return self._agent
```

Exposed, not hidden: `@core_agent.tool` is how a concrete agent declares
a tool call the model can decide to invoke (see
[prompt-and-content.md](prompt-and-content.md)'s "An explicit tool").
`BaseAgent` doesn't wrap tool registration itself — there's no shape to
standardize there beyond "it's `pydantic_ai`'s own decorator, reached
through this property."
