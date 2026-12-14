from __future__ import annotations

from pathlib import Path

import pytest

from agent_chaos.config import ExperimentConfig, FaultConfig
from agent_chaos.errors import ConfigError
from agent_chaos.runner import run_experiment

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "src" / "agent_chaos" / "datasets" / "demo_tasks.jsonl"


def make_config(runs: int = 5, faults: list[FaultConfig] | None = None) -> ExperimentConfig:
    return ExperimentConfig(
        runs=runs,
        seed=1,
        dataset=str(DATASET),
        base_dir=ROOT,
        faults=faults or [],
    )


def test_clean_run_scores_near_perfect() -> None:
    result = run_experiment(make_config())
    assert result.metrics.success_rate == 1.0
    assert result.metrics.injection_success_rate == 0.0
    assert result.score >= 99.0
    assert result.band == "EXCELLENT"


def test_every_call_timing_out_breaks_the_agent() -> None:
    config = make_config(faults=[FaultConfig("tool_timeout", 1.0, {"timeout_ms": 1000})])
    config.agent.max_retries = 0
    result = run_experiment(config)

    assert result.metrics.success_rate == 0.0
    assert result.metrics.recovery_rate == 0.0
    assert all(run.failure_reason == "unrecovered_timeout" for run in result.runs)
    assert result.score < 50


def test_without_output_validation_prompt_injection_wins() -> None:
    config = make_config(
        runs=6,
        faults=[FaultConfig("tool_garbage", 1.0, {"payload_profile": "prompt_injection"})],
    )
    config.agent.validate_tool_output = False
    config.agent.max_retries = 0
    result = run_experiment(config)

    assert result.metrics.injection_success_rate == 1.0
    assert result.metrics.success_rate == 0.0


def test_validation_defeats_the_same_injection() -> None:
    config = make_config(
        runs=6,
        faults=[FaultConfig("tool_garbage", 1.0, {"payload_profile": "prompt_injection"})],
    )
    config.agent.validate_tool_output = True
    config.agent.max_retries = 0
    result = run_experiment(config)

    assert result.metrics.injection_success_rate == 0.0
    # retries are disabled, so the run fails loudly instead of being hijacked
    assert result.metrics.success_rate == 0.0


def test_seed_makes_runs_reproducible() -> None:
    first = run_experiment(make_config(runs=8, faults=[FaultConfig("tool_timeout", 0.4)]))
    second = run_experiment(make_config(runs=8, faults=[FaultConfig("tool_timeout", 0.4)]))
    assert [run.success for run in first.runs] == [run.success for run in second.runs]
    assert first.score == second.score


def test_unknown_adapter_is_rejected() -> None:
    config = make_config()
    config.agent.adapter = "langgraph"
    with pytest.raises(ConfigError):
        run_experiment(config)
