"""
Parallel fan-out pattern: dispatch the same input to multiple agents concurrently,
then aggregate results.

Use this when: tasks are independent and can run simultaneously (e.g., analyze
the same document from multiple angles, run multiple model versions for comparison).
"""
from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from agents.base import BaseAgent
from core.config import settings
from core.logging import get_logger
from core.types import AgentResult, AgentStatus, AgentTask, OrchestrationResult

logger = get_logger(__name__)


async def run_parallel(
    agents: list[BaseAgent],
    shared_input: dict[str, Any],
    run_id: str | None = None,
    max_retries: int = 3,
    semaphore: asyncio.Semaphore | None = None,
) -> OrchestrationResult:
    """
    Run all agents concurrently on the same input.
    A semaphore limits concurrency to avoid overwhelming downstream APIs.
    """
    run_id = run_id or str(uuid.uuid4())
    semaphore = semaphore or asyncio.Semaphore(settings.max_parallel_agents)
    start = time.perf_counter()

    logger.info("parallel_fanout_started", run_id=run_id, agent_count=len(agents))

    async def _run_with_semaphore(agent: BaseAgent) -> AgentResult:
        async with semaphore:
            task = AgentTask(agent_name=agent.name, input=shared_input.copy())
            return await agent.execute(task, max_retries=max_retries)

    results = await asyncio.gather(*[_run_with_semaphore(a) for a in agents])

    failed = [r for r in results if r.status == AgentStatus.FAILED]
    overall = AgentStatus.FAILED if failed else AgentStatus.SUCCEEDED

    logger.info(
        "parallel_fanout_complete",
        run_id=run_id,
        total=len(results),
        succeeded=len(results) - len(failed),
        failed=len(failed),
        duration_s=round(time.perf_counter() - start, 3),
    )

    return OrchestrationResult(
        run_id=run_id,
        status=overall,
        results=list(results),
        error=f"{len(failed)} agents failed" if failed else None,
        total_duration_s=round(time.perf_counter() - start, 3),
    )
