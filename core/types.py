"""Shared types for the agent orchestration framework."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
import uuid


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class AgentTask:
    """A unit of work dispatched to an agent."""
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_name: str = ""
    input: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    task_id: str
    agent_name: str
    status: AgentStatus
    output: Any = None
    error: str | None = None
    attempts: int = 1
    duration_s: float = 0.0


@dataclass
class OrchestrationResult:
    run_id: str
    status: AgentStatus
    results: list[AgentResult] = field(default_factory=list)
    error: str | None = None
    total_duration_s: float = 0.0
