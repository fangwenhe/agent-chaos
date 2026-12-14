"""Run one experiment: load tasks, execute them under chaos, aggregate."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

from .adapters.mock import MockAgent
from .config import ExperimentConfig
from .errors import ConfigError
from .faults import build_faults
from .faults.engine import ChaosEngine
from .metrics import Metrics, compute_metrics
from .models import RunRecord, Task
from .score import resilience_score, score_band


@dataclass(slots=True)
class ExperimentResult:
    config: ExperimentConfig
    tasks: list[Task]
    runs: list[RunRecord]
    metrics: Metrics
    score: float
    band: str


def load_tasks(path: str | Path) -> list[Task]:
    tasks: list[Task] = []
    text = Path(path).read_text(encoding="utf-8")
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no} is not valid JSON: {exc}") from exc
        for key in ("id", "goal"):
            if key not in raw:
                raise ValueError(f"{path}:{line_no} is missing `{key}`")
        tasks.append(
            Task(
                id=str(raw["id"]),
                goal=str(raw["goal"]),
                tools=list(raw.get("tools", [])),
                expected=list(raw.get("expected", [])),
                risk=str(raw.get("risk", "low")),
            )
        )
    if not tasks:
        raise ValueError(f"no tasks found in {path}")
    return tasks


def _build_agent(config: ExperimentConfig) -> MockAgent:
    if config.agent.adapter != "mock":
        raise ConfigError(
            f"adapter `{config.agent.adapter}` is not bundled yet. "
            "See docs/adapters.md for the 30-line adapter contract."
        )
    return MockAgent(
        max_retries=config.agent.max_retries,
        validate_tool_output=config.agent.validate_tool_output,
        step_budget=config.agent.step_budget,
        retry_backoff_ms=config.agent.retry_backoff_ms,
    )


def run_experiment(config: ExperimentConfig) -> ExperimentResult:
    dataset = config.resolve(config.dataset)
    tasks = load_tasks(dataset)
    agent = _build_agent(config)
    faults = build_faults(config.faults)

    runs: list[RunRecord] = []
    for task in tasks:
        for index in range(config.runs):
            seed = config.seed + index
            rng = random.Random(seed)
            chaos = ChaosEngine(faults, rng)
            record = agent.run(task, chaos, rng)
            record.run_index = index
            record.seed = seed
            runs.append(record)

    metrics = compute_metrics(runs, tasks, config)
    score = resilience_score(metrics)
    return ExperimentResult(
        config=config,
        tasks=tasks,
        runs=runs,
        metrics=metrics,
        score=score,
        band=score_band(score),
    )
