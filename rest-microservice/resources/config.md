# Config Loading

- **One `BaseConfig` base class** (`commons/configs/base_config.py`) provides
  `.load(config_override=None, **init_kwargs)` and yaml+env layering
  (`pydantic-settings`) for every root settings class in the project.
- **A `.env` file for local secrets, `example.env` checked into the repo.**
  `BaseConfig`'s `model_config` sets `env_file=".env"` once, so
  `pydantic-settings`' built-in dotenv source picks it up automatically for
  every subclass — no per-config repetition, no bespoke loading. `.env`
  itself holds real local values (API keys, anything that shouldn't sit in
  `configs/*.yaml`) and is **always** in `.gitignore`, never committed.
  Alongside it, `example.env` **is** committed: every env var any config in
  the project reads, with a dummy/placeholder value — never a real
  secret — so setting the project up is `cp example.env .env` + fill in
  real values, not archaeology through every `*Config` class to find out
  what's needed. Variable names in both files follow the exact same
  `env_prefix`/`env_nested_delimiter="__"` rules as any other env override
  (see the bullets below) — `example.env` is a filled-in template of the
  real file's shape, not a separate naming scheme.

  ```python
  # commons/configs/base_config.py
  class BaseConfig(BaseSettings):
      model_config = SettingsConfigDict(
          env_nested_delimiter="__", extra="ignore", env_file=".env"
      )
  ```

  ```
  # example.env — committed, dummy values only
  WEATHER_API_KEY=dummy-key-for-local-dev
  ```

  Add a new line to `example.env` in the same commit that adds a config
  field reading a new env var — it drifts the moment that's forgotten.
- **Every settings class is its own independent root config** — never nest
  one settings class as a field inside another (`AppConfig.postgres:
  PostgresConnectionConfig` is wrong). Each is loaded on its own, once, at
  the entry point (`app.py`'s `main()`, see [app.md](app.md)) — never
  inside a builder, service, or
  repository — and each is registered into the pywire container on its own
  via `register_instance(instance, as_type=ItsOwnClass)`. This is what lets
  `commons/` (or any future module) autowire the narrow config it needs
  without importing another module's root config class. This applies to
  any settings that represent a standalone external dependency another
  module might need to autowire on its own — not just a database
  connection: `PostgresConnectionConfig` and a third-party API's credentials
  (`WeatherApiConfig`, `commons/configs/weather_api_config.py`) are both
  independent root configs for exactly this reason.
- **Two root configs may still share one YAML file.** Give the narrower one
  `yaml_config_section="<key>"` in its `model_config` (a built-in
  `pydantic-settings` feature, `YamlConfigSettingsSource`) so it reads only
  that top-level key of the shared file; the wider one reads the file's
  other top-level keys as normal and ignores the section it doesn't own
  (`extra="ignore"`, already on `BaseConfig`). Neither class references the
  other or knows the file is shared.

  ```python
  # commons/configs/postgres_connection_config.py
  class PostgresConnectionConfig(BaseConfig):
      model_config = SettingsConfigDict(
          frozen=True, yaml_file="configs/app_config.yaml", yaml_config_section="postgres"
      )
      host: str
      ...
  ```

  ```python
  # app.py::main()
  config = AppConfig.load()
  postgres_config = PostgresConnectionConfig.load()
  app = create_app(config, postgres_config)
  ```

- **Not every config needs to be its own root class.** A plain
  `BaseModel` field nested inside a `BaseConfig` is correct when the
  grouping has no standalone identity — no other module would ever
  `Autowired` it independently, it only makes sense as part of its parent.
  It has no `.load()` and no `yaml_config_section` of its own; it's
  populated by the parent's own YAML/env loading, via the
  `env_nested_delimiter="__"` already set on `BaseConfig`:

  ```python
  class RetryPolicy(BaseModel):
      max_attempts: int = 3
      backoff_seconds: float = 1.0

  class AppConfig(BaseConfig):
      model_config = SettingsConfigDict(frozen=True, yaml_file="configs/app_config.yaml")
      host: str = "0.0.0.0"
      port: int = 8000
      retry: RetryPolicy = RetryPolicy()
  ```

  If a pywire-managed component needs only that nested piece
  (`Autowired[RetryPolicy]`), it never gets the whole `AppConfig` handed
  to it — the composition root extracts the field from the already-loaded
  instance and registers it under its own type, same mechanism as any
  other config (see [pywire.md](pywire.md)):

  ```python
  # app.py
  config = AppConfig.load()
  container.register_instance(config, as_type=AppConfig)
  container.register_instance(config.retry, as_type=RetryPolicy)
  ```

- **Gotcha**: a `yaml_config_section` source reads and traverses the YAML
  file **eagerly, inside its own `__init__`** — before any other source
  (init kwargs, env vars) is merged. If the section is missing from the file
  (including when the file itself is missing), construction raises
  `KeyError`, even when every field is being supplied some other way (e.g. a
  test passing every field as a keyword argument). A class using
  `yaml_config_section` therefore needs that section present in its base
  YAML for **every** instantiation, not just `.load()` — tests should use an
  isolated `tmp_path` with the section written out, not a bare constructor
  call against a working directory that may not have the file.
