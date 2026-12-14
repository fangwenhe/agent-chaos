from .base import Fault, FaultEffect
from .engine import ChaosEngine
from .library import FAULT_TYPES, catalogue

__all__ = ["FAULT_TYPES", "ChaosEngine", "Fault", "FaultEffect", "build_faults", "catalogue"]


def build_faults(configs) -> list[Fault]:
    from ..errors import ConfigError

    faults: list[Fault] = []
    for config in configs:
        cls = FAULT_TYPES.get(config.type)
        if cls is None:
            available = ", ".join(sorted(FAULT_TYPES))
            raise ConfigError(f"unknown fault type `{config.type}`. available: {available}")
        faults.append(cls(rate=config.rate, **config.params))
    return faults
