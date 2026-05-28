"""Base agent interface — all workers implement this contract."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from core.logging import get_logger
from core.types import AgentResult, AgentStatus, AgentTask

logger = get_logger(__name__)


class BaseAgent(ABC):
    name: str = "base"

    @abstractmethod
    async def run(self, task: AgentTask) -> Any:
        """Execute the task. Raise on failure — retry logic is in the supervisor."""
        ...

    async def execute(self, task: AgentTask, max_retries: int = 3, base_delay: float = 1.0) -> AgentResult:
        """Execute with retry/backoff. Returns AgentResult regardless of success/failure."""
        import asyncio

        start = time.perf_counter()
        last_error: Exception | None = None

        for attempt in range(1, max_retries + 2):
            try:
                logger.info("agent_task_started", agent=self.name, task_id=task.task_id, attempt=attempt)
                output = await self.run(task)
                duration = time.perf_counter() - start
                logger.info(
                    "agent_task_succeeded",
                    agent=self.name,
                    task_id=task.task_id,
                    duration_s=round(duration, 3),
                    attempts=attempt,
                )
                return AgentResult(
                    task_id=task.task_id,
                    agent_name=self.name,
                    status=AgentStatus.SUCCEEDED,
                    output=output,
                    attempts=attempt,
                    duration_s=round(duration, 3),
                )
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "agent_task_failed",
                    agent=self.name,
                    task_id=task.task_id,
                    attempt=attempt,
                    error=str(exc),
                )
                if attempt <= max_retries:
                    delay = base_delay * (2 ** (attempt - 1))
                    await asyncio.sleep(delay)

        duration = time.perf_counter() - start
        return AgentResult(
            task_id=task.task_id,
            agent_name=self.name,
            status=AgentStatus.FAILED,
            error=str(last_error),
            attempts=max_retries + 1,
            duration_s=round(duration, 3),
        )
