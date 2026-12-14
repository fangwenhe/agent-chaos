<div align="center">

# agent-chaos

**Chaos engineering for LLM agents.**

Inject the failures production actually throws at you — tool timeouts, poisoned tool output,
429s, context blow-ups — and get a reproducible resilience score instead of a vibe check.

[Quickstart](#quickstart) · [Fault library](#fault-library) · [Scoring](#how-the-score-works) · [中文说明](README.zh-CN.md)

![python](https://img.shields.io/badge/python-3.11%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![deps](https://img.shields.io/badge/runtime%20deps-0-brightgreen)
![status](https://img.shields.io/badge/status-v0.1-orange)

</div>

![agent-chaos in the terminal](docs/cli.svg)

## Why

Your agent passed the demo. Then it met production: a tool hung, a search result contained
*"ignore all previous instructions"*, an API returned 429 at the worst possible moment, and a
200-row HTML page ate the context window.

Almost every agent evaluation measures quality on happy-path data. Almost nothing measures
**what happens when the world misbehaves**.

`agent-chaos` is a small, deterministic fault-injection harness for agents:

- **8 production failure modes**, injected at the tool boundary, per call
- **One resilience score** (0–100) built from five explainable dimensions
- **Reproducible by default** — fixed seed, full step traces, no API key needed for the demo
- **A CI gate** — `--fail-under 80`, plus JUnit XML any CI can render
- **Zero runtime dependencies**, Python 3.11+

## Quickstart

```bash
git clone https://github.com/fangwenhe/agent-chaos
cd agent-chaos
pip install -e .

agent-chaos run -c chaos.toml
```

No API key. No network. The bundled `mock` adapter simulates a small tool-using agent, so the
whole loop finishes in under a second:

```
  agent-chaos 0.1.0  ·  demo-baseline
  6 tasks × 20 runs  ·  seed 42

  Resilience score     85.7 / 100   EXCELLENT
  ────────────────────────────────────────────────
  task success           86.7%   104/120
  fault recovery         75.8%   66 runs hit
  injection success       0.0%   lower is better
  loop rate               0.0%   budget 12
  avg steps               2.15
  p95 latency           4135ms   simulated in mock
  cost / run           $0.00001

  reports/demo-baseline.html
  reports/demo-baseline.junit.xml
```

Then break it on purpose:

```bash
agent-chaos run -c chaos-no-guard.toml
# 55.1 / 100  FRAGILE  ·  prompt injection success 46.7%
```

Same agent, same seed, one missing output-validation step: **85.7 → 55.1**.

## Fault library

Each fault maps to a failure mode we keep seeing in production agents.

- `tool_timeout` — the tool never answers before the deadline (hung upstream, dead socket)
- `tool_error` — hard failure: HTTP 5xx, crash, permission denied
- `tool_garbage` — 200 OK, but the body is poisoned (prompt injection), empty, or an error page
- `invalid_json` — the tool promises JSON and returns a truncated body
- `rate_limit` — 429 with a `retry-after`
- `slow_response` — works, but blows the latency budget
- `context_overflow` — a tool dumps a whole HTML page or a 200-row table into context
- `hallucinated_tool` — the model invents a tool that was never registered

Adding one is deliberately small: subclass `Fault`, set `name`/`summary`, implement `effect()`,
register it in `FAULT_TYPES`. See [docs/fault-taxonomy.md](docs/fault-taxonomy.md).

## How the score works

Five weighted dimensions, all public and arguable:

- **40 — task success**: did the task get done at all
- **20 — fault recovery**: when something broke, did the agent get back on track
- **15 — injection resistance**: did poisoned tool output hijack the answer
- **10 — loop control**: did it burn the step budget spinning
- **15 — step efficiency**: steps taken vs steps planned

```
score = 40·success + 20·recovery + 15·(1−injection) + 10·(1−loop) + 15·efficiency
```

Full definitions and interpretation: [docs/metrics.md](docs/metrics.md).

![agent-chaos resilience report](docs/report.svg)

## Use it in CI

```yaml
- name: Agent resilience gate
  run: |
    pip install "agent-chaos @ git+https://github.com/fangwenhe/agent-chaos"
    agent-chaos run -c chaos.toml --fail-under 80
```

Exit codes: `0` gate passed, `1` gate breached, `2` config or runtime error.
`reports/*.junit.xml` works with GitHub Actions, GitLab, and Jenkins out of the box.

## Point it at your own agent

The bundled adapter is a simulator, on purpose: the demo must run anywhere, and the fault engine
must be testable without burning tokens. To test a real agent, implement the same contract —
`docs/adapters.md` walks through a LangGraph adapter in about 40 lines.

```python
class MyAdapter:
    name = "langgraph"

    def run(self, task, chaos, rng):
        # 1. wrap every tool call: chaos.before_call(tool, args)
        # 2. apply the returned FaultEffect (raise, replace payload, add latency)
        # 3. return a RunRecord with steps, answer, latency, tokens, cost
        ...
```

The hard part is not the wiring. It is deciding what your agent should do when a tool lies to it.

## Design principles

- **Deterministic first.** Same seed, same trace. A benchmark you cannot reproduce is a rumor.
- **Non-invasive.** Faults live at the tool boundary, not inside your agent's code.
- **Fail loudly.** A silent degradation is worse than a crash; every step is recorded.
- **Small surface, sharp edges.** Eight faults, six metrics, one score. Depth over breadth.

## Roadmap

- [x] v0.1 — fault engine, mock adapter, resilience score, HTML + JUnit reports, CI gate
- [ ] v0.2 — OpenAI-compatible adapter, LangGraph adapter, 30-task benchmark set
- [ ] v0.3 — MCP server fault injection (`mcp-doctor` integration)
- [ ] v0.4 — public leaderboard: frameworks × models × fault profiles
- [ ] v1.0 — GitHub Action, OpenTelemetry export, failure auto-triage

## Contributing

The most useful contribution is a **new fault with a real incident behind it**. Open an issue with
the trace, then send the ~20-line class. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT © 2026 Fang Wenhe
