"""Fault primitives: a fault decides whether to fire and what damage it does."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class FaultEffect:
    """What the chaos engine should do to one tool call."""

    kind: str
    fault: str
    payload: str | None = None
    latency_ms: float = 0.0
    note: str = ""


class Fault:
    """Base class. Subclass it, set `name` and `summary`, implement `effect`."""

    name: str = "fault"
    summary: str = ""

    def __init__(self, rate: float = 0.0, **params: Any) -> None:
        self.rate = rate
        self.params = params

    def maybe_fire(
        self, rng: random.Random, tool: str, args: dict[str, Any]
    ) -> FaultEffect | None:
        if self.rate <= 0.0:
            return None
        if rng.random() >= self.rate:
            return None
        return self.effect(rng, tool, args)

    def effect(self, rng: random.Random, tool: str, args: dict[str, Any]) -> FaultEffect:
        raise NotImplementedError
