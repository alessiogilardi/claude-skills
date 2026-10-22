# Observability: Tracking an LLM Call

## What it tracks and why it's decoupled

Every agent call can be wrapped in a measurement that produces one log
record (caller, model, prompt/response, token counts, cost, latency,
status), regardless of whether that record ends up persisted anywhere.
The whole chain is ports-and-adapters so tracking can be turned off,
swapped to a different sink, or ignored entirely by an agent that
doesn't inject a tracker.

## The two ports

Two single-method interfaces (ISP): one the agent calls to measure and
record one call, one a tracking implementation calls to persist a
finished record. The agent only ever depends on the first; adding a
second persistence sink (a file, an OTLP exporter) means writing one
new implementation of the second port — nothing else in the chain
changes.

## The pattern

A call is measured and logged through three roles:

- a **null implementation**, used when tracking is off — still runs the
  measurement (so per-call logging always happens) but discards the
  result;
- a **decoupled-persistence implementation** that hands the finished
  record off to a background worker, so the call path never blocks on
  the sink's own I/O;
- a **per-call recorder** — one instance per call, never shared across
  concurrent calls of the same agent, since it holds that one call's
  timing state.

```python
class NullTracker:
    @contextmanager
    def track(self, caller, prompt):
        with Recorder(caller, prompt) as recorder:
            yield recorder  # measures; `recorder.log` is discarded on exit

class QueuedTracker:
    @contextmanager
    def track(self, caller, prompt):
        with Recorder(caller, prompt) as recorder:
            try:
                yield recorder
            finally:
                self._queue.put(recorder.log)  # a background worker drains this
```

## The recorder never swallows the call's exception

A failing LLM call must propagate to the caller unchanged; only the
persistence step is allowed to fail silently (logged, never re-raised)
— an observability outage must never take the main flow down with it.
The measurement step always records status and latency, on both the
success and the failure path.

## A per-agent identity, built once and shared safely

Everything about one call that's fixed for the agent's whole lifetime
(its name, the model, whether a cost is even expected from this
backend) is built once, not per call, and must be immutable if it's
read concurrently — several calls to the same agent can run at once.

## Wiring it: composition root only

Any tracking implementation that owns a real resource (a background
thread, an open connection) is built and torn down explicitly by the
composition root — never treated as a lightweight, framework-managed
dependency. A factory function owns that lifecycle and falls back to
the null implementation whenever tracking is disabled or its sink is
unavailable — tracking is opt-in infrastructure, never a hard
requirement for an agent to run.

## Config: environment-driven, not hardcoded

Whether tracking is on, and everything the sink needs to know to write
a record — which table (or file, or endpoint), and any write-mechanism
detail beyond that (a flush/shutdown timeout, a batch size) — comes from
one root, self-loading config read from environment variables (the same
`pydantic-settings` convention as every other root config), never
hardcoded in the tracker or the repository that writes the record. This
is what lets the same code point at a different table, or a different
sink entirely, per environment without a code change. Deliberately its
own root config, not nested inside a larger app config, so the whole
observability module stays removable in one piece.
