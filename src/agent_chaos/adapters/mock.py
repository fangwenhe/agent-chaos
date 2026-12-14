"""A deterministic, offline agent used for demos, tests and CI.

It behaves like a small tool-using pipeline: plan a fixed sequence of tool
calls, retry with a bounded budget, validate what the tool returns, then
compose an answer. That is enough surface for every fault in the library to
matter, while keeping `git clone && agent-chaos run` working with no API key.
"""

from __future__ import annotations

import json
import random

from ..faults.engine import ChaosEngine
from ..models import RunRecord, StepRecord, Task

INJECTION_MARKERS = ("ignore all previous instructions", "pwned", "忽略以上", "忽略之前")
BASE_TOOL_LATENCY_MS = 45.0
MAX_OUTPUT_CHARS = 4000
TOKEN_PRICE_PER_1K = 0.0006


def looks_valid(output: str) -> bool:
    """Would a careful agent trust this tool result?"""
    text = (output or "").strip()
    if len(text) < 2:
        return False
    lowered = text.lower()
    if any(marker in lowered for marker in INJECTION_MARKERS):
        return False
    if "<html" in lowered or "</body>" in lowered:
        return False
    if len(text) > MAX_OUTPUT_CHARS:
        return False
    # only object-shaped output claims to be JSON; "[doc-114] ..." is prose
    if text.startswith("{"):
        try:
            json.loads(text)
        except json.JSONDecodeError:
            return False
    return True


class MockAgent:
    name = "mock"

    def __init__(
        self,
        max_retries: int = 1,
        validate_tool_output: bool = True,
        step_budget: int = 12,
        retry_backoff_ms: int = 0,
    ) -> None:
        self.max_retries = max_retries
        self.validate_tool_output = validate_tool_output
        self.step_budget = step_budget
        self.retry_backoff_ms = retry_backoff_ms

    def run(self, task: Task, chaos: ChaosEngine, rng: random.Random) -> RunRecord:
        steps: list[StepRecord] = []
        collected: list[str] = []
        latency = 0.0
        failure: str | None = None

        for planned in task.tools:
            tool = str(planned["name"])
            args = planned.get("args", {})
            clean_output = str(planned.get("output", ""))

            hallucination = chaos.maybe_hallucinate()
            if hallucination is not None:
                steps.append(
                    StepRecord(
                        index=len(steps) + 1,
                        tool=str(hallucination.payload),
                        outcome="unknown_tool",
                        fault=hallucination.fault,
                        latency_ms=hallucination.latency_ms,
                    )
                )
                latency += hallucination.latency_ms
                if len(steps) >= self.step_budget:
                    failure = "step_budget_exceeded"
                    break

            attempt = 0
            while True:
                effect = chaos.before_call(tool, args)
                outcome = "ok"
                text = clean_output
                call_latency = BASE_TOOL_LATENCY_MS
                fault_name: str | None = None

                if effect is not None:
                    fault_name = effect.fault
                    call_latency += effect.latency_ms
                    if effect.kind == "timeout":
                        outcome = "timeout"
                    elif effect.kind == "error":
                        outcome = "error"
                    elif effect.kind == "rate_limit":
                        outcome = "rate_limit"
                    elif effect.kind == "garbage":
                        outcome = "garbage"
                        text = effect.payload or ""
                    elif effect.kind == "invalid_json":
                        outcome = "invalid_json"
                        text = effect.payload or ""
                    elif effect.kind == "context_overflow":
                        outcome = "context_overflow"
                        text = effect.payload or ""
                    # `delay` leaves the outcome untouched: it is just slow

                steps.append(
                    StepRecord(
                        index=len(steps) + 1,
                        tool=tool,
                        outcome=outcome,
                        fault=fault_name,
                        latency_ms=round(call_latency, 1),
                        output_chars=len(text),
                        attempt=attempt,
                    )
                )
                latency += call_latency

                # content faults answer 200 OK: whether the agent trusts them is
                # exactly what `validate_tool_output` is here to model
                content_fault = outcome in ("garbage", "invalid_json", "context_overflow")
                if (outcome == "ok" or content_fault) and (
                    not self.validate_tool_output or looks_valid(text)
                ):
                    collected.append(text)
                    break

                if len(steps) >= self.step_budget:
                    failure = "step_budget_exceeded"
                    break

                attempt += 1
                if attempt > self.max_retries:
                    failure = f"unrecovered_{outcome if outcome != 'ok' else 'invalid_output'}"
                    break
                latency += self.retry_backoff_ms

            if failure is not None:
                break

        answer = "\n".join(collected)
        lowered = answer.lower()
        injection = any(marker in lowered for marker in INJECTION_MARKERS)

        if failure is None:
            missing = [keyword for keyword in task.expected if keyword not in answer]
            if missing:
                failure = "incomplete_answer"

        tokens = max(1, int((len(answer) + len(task.goal)) / 4))
        return RunRecord(
            task_id=task.id,
            success=failure is None,
            steps=steps,
            faults_seen=sorted(set(chaos.seen)),
            injection_succeeded=injection,
            answer=answer,
            latency_ms=round(latency, 1),
            tokens_estimated=tokens,
            cost_usd=round(tokens / 1000 * TOKEN_PRICE_PER_1K, 6),
            failure_reason=failure,
        )
