# Database Setup — Local Postgres

## Schema: manual SQL files, no migration runner

`./db/` holds numbered, plain SQL files applied in lexical order
(`0001_create_health_check.sql`, `0002_...`) — one file per logical
schema change, same "one scope per file" instinct as everywhere else in
this skill. There is no migration-tracking table and no runner script:
this mechanism covers **first-time local setup only**, not evolving the
schema of a database that already holds data.

This is deliberately the simple end of the complexity spectrum (same
spirit as [mappers.md](mappers.md)/[exceptions.md](exceptions.md) being
droppable for a small project) — when the project actually needs to
change the schema of a database with real data in it, that's a real
migration tool's job (Alembic or similar), not a hand-rolled
tracked-migration runner built ahead of that need.

## Local Postgres via Docker

`.docker/docker-compose.yaml` — one service, Postgres with the `vector`
extension already available:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: <app>
    ports:
      - "5432:5432"
    volumes:
      - ../db:/docker-entrypoint-initdb.d:ro
      - ../.volumes/postgres:/var/lib/postgresql/data
```

- `./db` is mounted read-only into `/docker-entrypoint-initdb.d` —
  Postgres's own entrypoint runs every `*.sql` file there, in lexical
  order, but **only the first time the container starts against an empty
  data directory**. This is exactly the "first-time setup only" case
  above: to re-run the SQL from scratch, remove the data volume.
- The actual database files live in `./.volumes` (gitignored — this is
  live Postgres data, never committed).
- The microservice's own container isn't part of this file yet — add a
  second service only when actually containerizing the app is a real
  need; until then `docker-compose up` brings up Postgres alone, and the
  app runs locally (`uv run serve`) pointed at it via
  `configs/app_config.yaml`.

## `.gitignore`

```
.volumes/
```
