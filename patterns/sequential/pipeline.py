"""
Sequential pipeline pattern: execute agents in order, passing output as input to the next.

Use this when: step N depends on step N-1's output (e.g., research → write → review).
"""
from __future__ import annotations

import time
import uuid
from typing import Any

from agents.base import BaseAgent
from core.logging import get_logger
from core.types import AgentResult, AgentStatus, AgentTask, OrchestrationResult

logger = get_logger(__name__)


async def run_sequential(
    agents: list[BaseAgent],
    initial_input: dict[str, Any],
    run_id: str | None = None,
    max_retries: int = 3,
) -> OrchestrationResult:
    """
    Run agents sequentially. Each agent receives the previous agent's output
    merged into its input dict under the key 'previous_output'.
    """
    run_id = run_id or str(uuid.uuid4())
    start = time.perf_counter()
    results: list[AgentResult] = []

    current_input = initial_input.copy()
    logger.info("sequential_pipeline_started", run_id=run_id, steps=len(agents))

    for agent in agents:
        task = AgentTask(agent_name=agent.name, input=current_input)
        result = await agent.execute(task, max_retries=max_retries)
        results.append(result)

        if result.status == AgentStatus.FAILED:
            logger.error(
                "sequential_pipeline_aborted",
                run_id=run_id,
                failed_at=agent.name,
                error=result.error,
            )
            return OrchestrationResult(
                run_id=run_id,
                status=AgentStatus.FAILED,
                results=results,
                error=f"Pipeline aborted at {agent.name}: {result.error}",
                total_duration_s=round(time.perf_counter() - start, 3),
            )

        # Pass output forward
        current_input = {**current_input, "previous_output": result.output}

    logger.info(
        "sequential_pipeline_complete",
        run_id=run_id,
        steps_completed=len(results),
        duration_s=round(time.perf_counter() - start, 3),
    )
    return OrchestrationResult(
        run_id=run_id,
        status=AgentStatus.SUCCEEDED,
        results=results,
        total_duration_s=round(time.perf_counter() - start, 3),
    )
