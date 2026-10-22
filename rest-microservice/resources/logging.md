# Logging

## `commons/logging_setup.py` — one module, one function

Not `commons/logging.py` — naming it that invites confusion with the
stdlib `logging` module every file in it imports (harmless in Python 3's
import system, but still a needless trap for autocomplete and for anyone
skimming imports).

```python
"""Logging setup and per-module logger creation, shared across the project."""

import logging
import sys
from logging.handlers import RotatingFileHandler

from .configs import LoggingConfig


def configure_logging(config: LoggingConfig) -> None:
    """Configures the root logger with a stdout handler, and a file one if enabled.

    Call once, at process startup — before anything else logs, and before
    `AppConfig.load()` (see app.md's `main()`).
    """
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)

    handlers: list[logging.Handler] = [stdout_handler]

    if config.file_path is not None:
        config.file_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            config.file_path, maxBytes=config.max_bytes, backupCount=config.backup_count
        )
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)

    root = logging.getLogger()
    root.setLevel(config.level)
    root.handlers = handlers
```

Every module that logs does exactly this, nothing else:

```python
import logging

logger = logging.getLogger(__name__)
```

## Config: its own root config, env-driven

`LoggingConfig(BaseConfig)`, same independent-root-config shape as every
other setting (see [config.md](config.md)) — but no `yaml_config_section`:
log level and output are the kind of knob ops flips per-environment via
env vars, not something worth round-tripping through a versioned YAML
file. File logging is opt-in: `file_path` defaults to `None`, and stays
that way — stdout only — until an environment actually sets it.

```python
class LoggingConfig(BaseConfig):
    model_config = SettingsConfigDict(env_prefix="LOG_")

    level: str = "INFO"
    file_path: Path | None = None
    max_bytes: int = 10_000_000
    backup_count: int = 3
```

`LOG_LEVEL`, `LOG_FILE_PATH`, `LOG_MAX_BYTES`, `LOG_BACKUP_COUNT` override
the defaults; setting `LOG_FILE_PATH` is what turns file logging on.
Loaded and applied first, before anything else, in `app.py`'s `main()`
(see [app.md](app.md)):

```python
def main() -> None:
    configure_logging(LoggingConfig.load())
    config = AppConfig.load()
    ...
```

## Lazy evaluation — always

`logger.info("Connected to %s:%s", host, port)`, never
`logger.info(f"Connected to {host}:{port}")`. The `%`-style deferred
interpolation only formats the string if that record is actually going to
be emitted at the configured level; an f-string pays the formatting cost
unconditionally, even when the level filters the record out.

This only covers the *formatting* cost, not the cost of *constructing* an
expensive argument (e.g. serializing a large object just to pass it in).
For that, gate the call itself:

```python
if logger.isEnabledFor(logging.DEBUG):
    logger.debug("Payload: %s", expensive_to_build_repr(payload))
```

## Who logs what

No component is off-limits — `DEBUG` in particular is fair game anywhere
(a repository's query, a router's raw payload) since it costs nothing
unless someone turns it on (see "Lazy evaluation" above). The guidance
below is about where logging *concentrates* at `INFO` and above, not
where it's forbidden:

- **Repository**: rarely logs above `DEBUG` — an error still propagates
  unchanged (see [repositories.md](repositories.md)) rather than being
  logged and re-raised, since that's noise before anyone has decided
  whether it's actually a problem.
- **Service**: does most of the `INFO`-and-above logging — genuinely
  significant business events, not "entering/exiting" tracing.
- **Exception handler**: logs at the point of translation into an HTTP
  status (see [exceptions.md](exceptions.md)) — the one place that
  already knows the request's disposition.
- **Router**: thin controller, no business logic (see
  [routers.md](routers.md)) — so little worth logging above `DEBUG`, but
  not banned from it either.

## Never log a secret

A `SecretStr` field already masks itself in `repr()`/`str()` — the actual
rule is narrower: never call `.get_secret_value()` inside a log line.
