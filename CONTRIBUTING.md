# Contributing

The most valuable contribution is **a fault with a real incident behind it**.

## The best PR: a new fault

1. Open an issue with the trace or a description of the incident. What did the tool return?
   What did the agent do? What should it have done?
2. Add a class to `src/agent_chaos/faults/library.py`:

```python
class MyFault(Fault):
    name = "my_fault"
    summary = "One line a stranger can understand."

    def effect(self, rng, tool, args):
        return FaultEffect(kind="timeout", fault=self.name, latency_ms=3000)
```

3. Register it in `FAULT_TYPES`.
4. Add a test in `tests/test_faults.py` (rate 0 never fires, rate 1 always fires).
5. Document the symptom in `docs/fault-taxonomy.md`.

That's it. No architecture review needed for a fault that is honest about what it simulates.

## Other useful PRs

- An adapter for a framework you actually use (`docs/adapters.md`).
- A benchmark task that exposes a real failure (`src/agent_chaos/datasets/`).
- A report improvement that makes a failure easier to read.
- A doc fix — especially "I followed the README and got stuck at step 3".

## Ground rules

- `ruff check src tests` and `pytest` must pass.
- Keep the runtime dependency count at zero. A PR that adds a dependency needs a very good reason.
- Determinism is non-negotiable: any new randomness must flow through the seeded `rng`.
- Be kind. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
agent-chaos run -c chaos.toml
```

The demo has no network calls and finishes in under a second, so there is no excuse not to run it
before opening a PR.
