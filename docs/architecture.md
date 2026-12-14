# Architecture

Three layers, one direction of data flow.

```
tasks.jsonl ──► runner ──► agent adapter ──► tool calls
                  │              │                │
                  │              │          chaos engine (8 faults, per call)
                  │              │                │
                  │              └──► RunRecord ◄─┘
                  │                     │
                  └──► metrics ──► score ──► HTML / JUnit / exit code
```

## Module map

- `config.py` — TOML in, validated dataclasses out. Zero third-party parsing.
- `models.py` — `Task`, `StepRecord`, `RunRecord`. Everything else is a pure function of these.
- `faults/base.py` — `Fault` and `FaultEffect`, the whole injection contract.
- `faults/library.py` — the eight faults. One class each, ~15 lines.
- `faults/engine.py` — decides whether a fault fires, resolves collisions by severity, records what fired.
- `adapters/mock.py` — the reference agent: retries, validates, composes an answer.
- `runner.py` — seeds the RNG per run, executes tasks × runs, aggregates.
- `metrics.py` — success / recovery / injection / loop / efficiency / p95 / cost.
- `score.py` — the weighted 0–100 composite.
- `report/` — self-contained HTML (no JS, no CDN) and JUnit XML.

## Why the seed matters

An agent is a stochastic system. Reporting "it failed once" is meaningless. For every task we run
`runs` repetitions, each with `seed + i`. Because `random.Random` is deterministic and every fault
draw goes through one engine instance, the same config always produces the same trace — which is
what makes a *regression* detectable.

This is also why the score is a rate, not a boolean.

## Why the fault lives at the tool boundary

Putting `if random() < 0.1: raise` inside your agent tests your own patch, not the agent's
behaviour. Intercepting the tool call instead means:

1. the agent code stays untouched;
2. the same fault library works for LangGraph, OpenAI SDK, or a home-grown loop;
3. the trace records both what the tool was supposed to return and what the agent saw.

## Why the demo agent is a simulator

The demo must run in CI, on a laptop, with no key and no network. The simulator has the same
control flow as a real agent (plan → call → validate → retry → answer) and the same failure
surface, so the fault engine is exercised end to end without spending a token.

Real adapters are documented in `adapters.md` and share the identical `run(task, chaos, rng)` contract.

## Extension points

- **New fault** — subclass `Fault`, register in `FAULT_TYPES`.
- **New adapter** — implement `run()` returning a `RunRecord`.
- **New metric** — add to `metrics.py`, weight it in `score.py`, document it in `metrics.md`.
- **New report** — consume `ExperimentResult`; HTML and JUnit are the reference implementations.
