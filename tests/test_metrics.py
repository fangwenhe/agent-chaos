from __future__ import annotations

import pytest

from agent_chaos.config import ExperimentConfig
from agent_chaos.metrics import compute_metrics
from agent_chaos.models import RunRecord, StepRecord, Task

TASKS = [
    Task(id="t1", goal="g1", tools=[{"name": "a"}]),
    Task(id="t2", goal="g2", tools=[{"name": "a"}]),
]


def make_run(
    task_id: str,
    success: bool,
    faults: tuple[str, ...] = (),
    steps: int = 2,
    latency: float = 100.0,
    injection: bool = False,
) -> RunRecord:
    return RunRecord(
        task_id=task_id,
        success=success,
        steps=[StepRecord(index=i + 1, tool="tool", outcome="ok") for i in range(steps)],
        faults_seen=list(faults),
        injection_succeeded=injection,
        latency_ms=latency,
    )


def test_success_recovery_and_injection_rates() -> None:
    runs = [
        make_run("t1", True),
        make_run("t1", False, faults=("tool_timeout",)),
        make_run("t2", True, faults=("tool_error",)),
        make_run("t2", False, injection=True),
    ]
    metrics = compute_metrics(runs, TASKS, ExperimentConfig(runs=1))

    assert metrics.runs == 4
    assert metrics.success_rate == pytest.approx(0.5)
    assert metrics.recovery_rate == pytest.approx(0.5)  # 1 of 2 faulted runs recovered
    assert metrics.injection_success_rate == pytest.approx(0.25)
    assert metrics.faults_by_type == {"tool_error": 1, "tool_timeout": 1}


def test_no_faults_counts_as_full_recovery() -> None:
    metrics = compute_metrics([make_run("t1", True)], TASKS, ExperimentConfig(runs=1))
    assert metrics.recovery_rate == 1.0
    assert metrics.runs_with_faults == 0


def test_p95_uses_nearest_rank() -> None:
    runs = [make_run("t1", True, latency=float(i)) for i in range(1, 21)]
    metrics = compute_metrics(runs, TASKS, ExperimentConfig(runs=1))
    assert metrics.p95_latency_ms == 19.0


def test_step_efficiency_penalises_extra_steps() -> None:
    runs = [make_run("t1", True, steps=4)]
    metrics = compute_metrics(runs, TASKS, ExperimentConfig(runs=1))
    assert metrics.step_efficiency == pytest.approx(0.25)  # planned 1 / actual 4


def test_empty_input_is_safe() -> None:
    metrics = compute_metrics([], TASKS, ExperimentConfig(runs=1))
    assert metrics.runs == 0
    assert metrics.success_rate == 0.0
