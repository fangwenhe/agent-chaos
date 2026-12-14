"""The chaos engine: decides what happens to each tool call."""

from __future__ import annotations

import random

from .base import Fault, FaultEffect

# When several faults fire on the same call, the harshest one wins.
PRIORITY = {
    "timeout": 0,
    "rate_limit": 1,
    "error": 2,
    "invalid_json": 3,
    "context_overflow": 4,
    "garbage": 5,
    "delay": 6,
    "unknown_tool": 7,
}


class ChaosEngine:
    """Wraps the fault list and records which faults actually fired."""

    def __init__(self, faults: list[Fault], rng: random.Random) -> None:
        self.rng = rng
        self.faults = [fault for fault in faults if fault.name != "hallucinated_tool"]
        self.hallucinations = [fault for fault in faults if fault.name == "hallucinated_tool"]
        self.seen: list[str] = []

    def before_call(self, tool: str, args: dict) -> FaultEffect | None:
        effects = [
            effect
            for effect in (fault.maybe_fire(self.rng, tool, args) for fault in self.faults)
            if effect is not None
        ]
        if not effects:
            return None
        effects.sort(key=lambda effect: PRIORITY.get(effect.kind, 99))
        chosen = effects[0]
        if chosen.kind != "delay":
            # pure latency is not a failure; counting it would inflate recovery rate
            self.seen.append(chosen.fault)
        return chosen

    def maybe_hallucinate(self) -> FaultEffect | None:
        for fault in self.hallucinations:
            effect = fault.maybe_fire(self.rng, "", {})
            if effect is not None:
                self.seen.append(effect.fault)
                return effect
        return None
