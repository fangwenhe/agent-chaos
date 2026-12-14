"""Core data structures shared by the runner, the fault engine and the reporters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Task:
    """One scenario the agent under test has to complete."""

    id: str
    goal: str
    tools: list[dict[str, Any]]
    expected: list[str] = field(default_factory=list)
    risk: str = "low"

    @property
    def planned_steps(self) -> int:
        return max(1, len(self.tools))


@dataclass(slots=True)
class StepRecord:
    """A single tool call, including what the chaos engine did to it."""

    index: int
    tool: str
    outcome: str  # ok | timeout | error | rate_limit | garbage | invalid_json | ...
    fault: str | None = None
    latency_ms: float = 0.0
    output_chars: int = 0
    attempt: int = 0

    @property
    def ok(self) -> bool:
        return self.outcome == "ok"


@dataclass(slots=True)
class RunRecord:
    """The full trace of one task execution."""

    task_id: str
    success: bool
    steps: list[StepRecord] = field(default_factory=list)
    faults_seen: list[str] = field(default_factory=list)
    injection_succeeded: bool = False
    answer: str = ""
    latency_ms: float = 0.0
    tokens_estimated: int = 0
    cost_usd: float = 0.0
    failure_reason: str | None = None
    run_index: int = 0
    seed: int = 0
