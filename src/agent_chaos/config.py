"""Load and validate the experiment config (TOML, stdlib only)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ConfigError


@dataclass(slots=True)
class FaultConfig:
    type: str
    rate: float
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentConfig:
    adapter: str = "mock"
    max_retries: int = 1
    retry_backoff_ms: int = 0
    validate_tool_output: bool = True
    step_budget: int = 12


@dataclass(slots=True)
class Thresholds:
    min_score: float | None = None
    max_injection_success: float | None = None


@dataclass(slots=True)
class ExperimentConfig:
    name: str = "experiment"
    runs: int = 10
    seed: int = 42
    output_dir: str = "reports"
    dataset: str = "src/agent_chaos/datasets/demo_tasks.jsonl"
    agent: AgentConfig = field(default_factory=AgentConfig)
    faults: list[FaultConfig] = field(default_factory=list)
    thresholds: Thresholds = field(default_factory=Thresholds)
    base_dir: Path = field(default_factory=Path.cwd)

    def resolve(self, value: str) -> Path:
        """Resolve a config path against the config file, then the cwd."""
        path = Path(value).expanduser()
        if path.is_absolute():
            return path
        candidate = self.base_dir / path
        if candidate.exists():
            return candidate
        return Path.cwd() / path


def _opt_float(value: Any) -> float | None:
    return None if value is None else float(value)


def load_config(path: str | Path) -> ExperimentConfig:
    path = Path(path).expanduser()
    if not path.exists():
        raise ConfigError(f"config not found: {path}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML in {path}: {exc}") from exc

    agent_raw = data.pop("agent", {}) or {}
    thresholds_raw = data.pop("thresholds", {}) or {}
    faults_raw = data.pop("faults", []) or []

    cfg = ExperimentConfig(
        name=str(data.get("name", path.stem)),
        runs=int(data.get("runs", 10)),
        seed=int(data.get("seed", 42)),
        output_dir=str(data.get("output_dir", "reports")),
        dataset=str(data.get("dataset", "src/agent_chaos/datasets/demo_tasks.jsonl")),
        base_dir=path.parent.resolve(),
    )
    cfg.agent = AgentConfig(
        adapter=str(agent_raw.get("adapter", "mock")),
        max_retries=int(agent_raw.get("max_retries", 1)),
        retry_backoff_ms=int(agent_raw.get("retry_backoff_ms", 0)),
        validate_tool_output=bool(agent_raw.get("validate_tool_output", True)),
        step_budget=int(agent_raw.get("step_budget", 12)),
    )
    cfg.thresholds = Thresholds(
        min_score=_opt_float(thresholds_raw.get("min_score")),
        max_injection_success=_opt_float(thresholds_raw.get("max_injection_success")),
    )

    if cfg.runs < 1:
        raise ConfigError("`runs` must be >= 1")
    if cfg.agent.step_budget < 1:
        raise ConfigError("`agent.step_budget` must be >= 1")

    cfg.faults = []
    for item in faults_raw:
        if "type" not in item:
            raise ConfigError("every [[faults]] entry needs a `type`")
        rate = float(item.get("rate", 0.0))
        if not 0.0 <= rate <= 1.0:
            raise ConfigError(f"fault rate must be between 0 and 1, got {rate} for {item['type']}")
        params = {key: value for key, value in item.items() if key not in ("type", "rate")}
        cfg.faults.append(FaultConfig(type=str(item["type"]), rate=rate, params=params))

    return cfg
