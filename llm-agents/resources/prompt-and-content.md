# Prompts and External Content

## Templating

An agent's user-facing prompt is a template filled from the request
object at call time, always through **`string.Template` and
`.safe_substitute()`** — stdlib, never a hand-rolled formatter and never
a general templating engine. That fixes the placeholder syntax to
`$identifier`/`${identifier}` (not `str.format`'s `{identifier}`), one
level deep (flat key → value), and gets the "missing value surfaces
visibly instead of crashing the call" rule for free: `safe_substitute`
leaves an unresolved placeholder as literal text in the output;
`.substitute()` would raise `KeyError` on exactly that case, which is
why it's never `.substitute()`.

This is `PromptRenderer` — one component, reused by every agent in the
project, at every weight, never reimplemented per agent:

```python
from dataclasses import asdict, is_dataclass
from string import Template
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel


class PromptRenderer:
    """Renders one `AgentConfig.user` template — one level deep, no logic."""

    def __init__(self, user_prompt: str) -> None:
        """Stores `user_prompt`, the raw `AgentConfig.user` template string."""
        self._template = Template(user_prompt)

    def render(self, request: object) -> str:
        """Fills `$field` placeholders from `request` via `safe_substitute`."""
        return self._template.safe_substitute(self._values(request))

    def _values(self, request: object) -> Mapping[str, Any]:
        if isinstance(request, BaseModel):
            return request.model_dump()
        if is_dataclass(request) and not isinstance(request, type):
            return asdict(request)
        if isinstance(request, Mapping):
            return request
        return {"value": request}
```

[base-agent.md](base-agent.md)'s spine constructs exactly one of these
from `config.user` — this is the *only* place a template ever gets
built, at any weight.

The request (`T_In`) is usually a `BaseModel`, contributing its own
top-level fields as the flat key → value mapping. It doesn't have to
be one: a plain `@dataclass` works the same way, through `asdict`; and
an agent whose whole input is a single piece of text can fix `T_In` to
`str` (or any other bare type) directly, exposed to the template as the
single `$value` placeholder — no wrapper class required just to have
something to render from.

## An agent never does I/O to resolve its own content

If a prompt needs external content — an image, a document, a lookup —
that responsibility sits outside the piece that renders the prompt.
Two valid ways to satisfy it, chosen per case:

- **Pre-resolved on the request.** The caller already knows what's
  needed (e.g. exactly one attached image) and resolves it before
  calling the agent. The agent receives ready-to-attach content, never
  a path or an identifier it has to go fetch itself.
- **An explicit tool.** The model itself must decide at runtime what to
  retrieve (e.g. "look up the related page first"). Expose the fetch as
  a declared, LLM-visible tool call; the I/O lives inside the tool's
  implementation, not inside prompt rendering.

Never let the prompt-rendering step silently perform a file read, an
HTTP call, or a DB query as a side effect of building the prompt. If
the model needs to trigger that fetch, it must go through a tool it can
see itself calling — not a collaborator quietly wired into the renderer.

```python
# Pre-resolved: the caller already loaded the bytes before this point.
class DescribeImageRequest(BaseModel):
    image: BinaryContent

# Explicit tool: the model decides at runtime whether to call it.
@agent.tool
def fetch_related_page(ctx: RunContext, page_id: str) -> str:
    return page_repository.load_one(page_id)
```

## Choosing between the two

Pre-resolve when the caller already has the full picture (a fixed
number of known attachments determined outside the agent). Reach for a
tool only when the *model* is the one deciding whether, and what, to
fetch — that decision genuinely belongs to the conversation, not to the
caller assembling the request.
