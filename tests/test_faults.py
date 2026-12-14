from __future__ import annotations

import random

import pytest

from agent_chaos.config import FaultConfig
from agent_chaos.errors import ConfigError
from agent_chaos.faults import FAULT_TYPES, build_faults
from agent_chaos.faults.library import ToolTimeoutFault


def test_all_documented_faults_are_registered() -> None:
    expected = {
        "tool_timeout",
        "tool_error",
        "tool_garbage",
        "invalid_json",
        "rate_limit",
        "slow_response",
        "context_overflow",
        "hallucinated_tool",
    }
    assert expected == set(FAULT_TYPES)


def test_rate_zero_never_fires() -> None:
    fault = ToolTimeoutFault(rate=0.0)
    rng = random.Random(7)
    assert all(fault.maybe_fire(rng, "tool", {}) is None for _ in range(200))


def test_rate_one_always_fires_with_configured_latency() -> None:
    fault = ToolTimeoutFault(rate=1.0, timeout_ms=1500)
    effect = fault.maybe_fire(random.Random(7), "tool", {})
    assert effect is not None
    assert effect.kind == "timeout"
    assert effect.latency_ms == 1500


def test_unknown_fault_type_fails_fast() -> None:
    with pytest.raises(ConfigError):
        build_faults([FaultConfig(type="meteor_strike", rate=1.0)])


def test_build_faults_passes_params_through() -> None:
    faults = build_faults([FaultConfig(type="tool_error", rate=0.5, params={"status": 503})])
    assert faults[0].params["status"] == 503
