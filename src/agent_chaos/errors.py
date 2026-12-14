"""Exceptions raised across the agent / tool boundary."""

from __future__ import annotations


class AgentChaosError(Exception):
    """Base class for every error this package raises on purpose."""


class ConfigError(AgentChaosError):
    """The experiment config is missing or invalid."""


class ToolError(AgentChaosError):
    """A tool returned a hard failure (HTTP 5xx, crash, malformed response)."""

    def __init__(self, message: str, status: int = 500) -> None:
        super().__init__(message)
        self.status = status


class ToolTimeout(AgentChaosError):
    """A tool did not answer before the deadline."""


class RateLimited(AgentChaosError):
    """The upstream provider asked us to back off."""

    def __init__(self, message: str = "rate limited", retry_after_ms: int = 1000) -> None:
        super().__init__(message)
        self.retry_after_ms = retry_after_ms


class UnknownTool(AgentChaosError):
    """The model invented a tool name that does not exist in the registry."""
