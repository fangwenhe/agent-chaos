# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-13

### Added

- Fault engine with 8 production failure modes: `tool_timeout`, `tool_error`, `tool_garbage`,
  `invalid_json`, `rate_limit`, `slow_response`, `context_overflow`, `hallucinated_tool`.
- Deterministic runner: fixed seed, per-run RNG, full step traces.
- Five weighted metrics aggregated into a 0–100 resilience score.
- Reference `mock` adapter that runs offline with no API key.
- Self-contained HTML report (no JS, no CDN).
- JUnit XML output and `--fail-under` CI gate.
- `agent-chaos init`, `agent-chaos faults`, and `agent-chaos run` commands.
- Zero runtime dependencies; Python 3.11+.

### Known limitations

- Task set is 6 demo tasks; not yet statistically meaningful.
- Faults are sampled independently; cascading failures are not modelled.
- Injection detection is marker-based and will under-report in the wild.

[0.1.0]: https://github.com/fangwenhe/agent-chaos/releases/tag/v0.1.0
