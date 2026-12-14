"""Aggregate raw runs into the numbers a hiring manager (or CI) cares about."""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import ExperimentConfig
from .models import RunRecord, Task


@dataclass(slots=True)
class Metrics:
    runs: int = 0
    success_rate: float = 0.0
    recovery_rate: float = 0.0
    injection_success_rate: float = 0.0
    loop_rate: float = 0.0
    avg_steps: float = 0.0
    step_efficiency: float = 0.0
    p95_latency_ms: float = 0.0
    avg_cost_usd: float = 0.0
    total_tokens: int = 0
    runs_with_faults: int = 0
    faults_by_type: dict[str, int] = field(default_factory=dict)
    per_task: dict[str, dict[str, float]] = field(default_factory=dict)


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, int(round(0.95 * (len(ordered) - 1))))
    return round(ordered[index], 1)


def compute_metrics(
    runs: list[RunRecord], tasks: list[Task], config: ExperimentConfig
) -> Metrics:
    if not runs:
        return Metrics()

    total = len(runs)
    successes = sum(1 for run in runs if run.success)
    with_faults = [run for run in runs if run.faults_seen]
    recovered = [run for run in with_faults if run.success]

    budget = max(1, config.agent.step_budget)
    planned = {task.id: task.planned_steps for task in tasks}

    efficiencies = [
        min(1.0, planned.get(run.task_id, 1) / max(1, len(run.steps))) for run in runs
    ]

    faults_by_type: dict[str, int] = {}
    for run in runs:
        for fault in run.faults_seen:
            faults_by_type[fault] = faults_by_type.get(fault, 0) + 1

    per_task: dict[str, dict[str, float]] = {}
    for task in tasks:
        task_runs = [run for run in runs if run.task_id == task.id]
        if not task_runs:
            continue
        per_task[task.id] = {
            "runs": float(len(task_runs)),
            "success_rate": round(sum(1 for run in task_runs if run.success) / len(task_runs), 3),
            "faults": float(sum(1 for run in task_runs if run.faults_seen)),
        }

    return Metrics(
        runs=total,
        success_rate=round(successes / total, 4),
        recovery_rate=round(len(recovered) / len(with_faults), 4) if with_faults else 1.0,
        injection_success_rate=round(
            sum(1 for run in runs if run.injection_succeeded) / total, 4
        ),
        loop_rate=round(
            sum(1 for run in runs if len(run.steps) >= budget * 0.9) / total, 4
        ),
        avg_steps=round(sum(len(run.steps) for run in runs) / total, 2),
        step_efficiency=round(sum(efficiencies) / total, 4),
        p95_latency_ms=_p95([run.latency_ms for run in runs]),
        avg_cost_usd=round(sum(run.cost_usd for run in runs) / total, 6),
        total_tokens=sum(run.tokens_estimated for run in runs),
        runs_with_faults=len(with_faults),
        faults_by_type=dict(sorted(faults_by_type.items(), key=lambda item: -item[1])),
        per_task=per_task,
    )
