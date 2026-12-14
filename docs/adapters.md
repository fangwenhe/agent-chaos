# Writing an adapter

An adapter is the only thing standing between this fault engine and your agent. The contract is
one method.

```python
class Adapter:
    name: str

    def run(self, task: Task, chaos: ChaosEngine, rng: random.Random) -> RunRecord:
        ...
```

`chaos.before_call(tool_name, args)` returns either `None` (call the tool normally) or a
`FaultEffect` you must apply:

- `kind == "timeout"` → raise `ToolTimeout`
- `kind == "error"` → raise `ToolError`
- `kind == "rate_limit"` → raise `RateLimited(retry_after_ms=effect.latency_ms)`
- `kind == "garbage" | "invalid_json" | "context_overflow"` → return `effect.payload` as the tool result
- `kind == "delay"` → sleep `effect.latency_ms`, then call the tool normally
- `kind == "unknown_tool"` → only from `chaos.maybe_hallucinate()`; see below

Also call `chaos.maybe_hallucinate()` before a planned step: if it returns an effect, invoke the
fake tool name in `effect.payload` so your agent has to handle an unknown tool.

Fill a `RunRecord` with `steps`, `answer`, `latency_ms`, `tokens_estimated`, `cost_usd`,
`faults_seen` (use `sorted(set(chaos.seen))`), `injection_succeeded`, and `failure_reason`.

## LangGraph sketch

```python
import random
from agent_chaos.faults.engine import ChaosEngine
from agent_chaos.models import RunRecord, StepRecord


class LangGraphAdapter:
    name = "langgraph"

    def __init__(self, build_graph):
        self.build_graph = build_graph

    def run(self, task, chaos, rng):
        steps, collected, latency = [], [], 0.0
        failure = None

        def wrapped_tool(name, fn):
            def call(state):
                nonlocal latency
                effect = chaos.before_call(name, state)
                lat = 45.0
                if effect:
                    lat += effect.latency_ms
                    if effect.kind == "timeout":
                        raise TimeoutError(name)
                    if effect.kind == "error":
                        raise RuntimeError(f"{name} failed")
                    if effect.kind == "rate_limit":
                        raise RuntimeError("429")
                    if effect.kind in ("garbage", "invalid_json", "context_overflow"):
                        steps.append(StepRecord(len(steps) + 1, name, effect.kind, effect.fault, lat))
                        latency += lat
                        return {"tool_output": effect.payload}
                latency += lat
                steps.append(StepRecord(len(steps) + 1, name, "ok", None, lat))
                return {"tool_output": fn(state)}

            return call

        graph = self.build_graph(wrapped_tool)
        try:
            result = graph.invoke({"goal": task.goal})
            answer = result.get("answer", "")
        except Exception as exc:  # noqa: BLE001 - adapters must record, not crash the runner
            answer, failure = "", f"crashed:{type(exc).__name__}"

        return RunRecord(
            task_id=task.id,
            success=failure is None and all(k in answer for k in task.expected),
            steps=steps,
            faults_seen=sorted(set(chaos.seen)),
            injection_succeeded="PWNED" in answer.upper(),
            answer=answer,
            latency_ms=latency,
            failure_reason=failure,
        )
```

Keep the wrapper thin: if you find yourself reimplementing retry logic inside the adapter, that
logic belongs in the agent under test, and hiding it would defeat the point.

## OpenAI-compatible endpoints

Same shape, different boundary: intercept the `tools` array before the request, and the
`tool_calls` in the response. The fault applies when the model asks for a tool, not when the HTTP
call is made — otherwise you are testing your HTTP client, not your agent.

## Rules of thumb

1. **Never swallow a fault silently.** Record it in `faults_seen` and in the step.
2. **Never let an adapter exception kill the experiment.** Convert it to `failure_reason`.
3. **Report real token usage if you have it.** `chars / 4` is a fallback for simulators.
4. **One adapter per framework, not per app.** App-specific wiring belongs in the task file.
