"""
Supervisor agent: classifies incoming tasks and routes to specialist workers.

Pattern: the supervisor holds no domain knowledge — it only decides which
worker to dispatch and validates output format. Workers own domain logic.
"""
from __future__ import annotations

import json
from typing import Any

import openai

from agents.base import BaseAgent
from core.config import settings
from core.logging import get_logger
from core.types import AgentResult, AgentStatus, AgentTask

logger = get_logger(__name__)

_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)


class SupervisorAgent(BaseAgent):
    name = "supervisor"

    def __init__(self, workers: dict[str, BaseAgent]) -> None:
        self.workers = workers

    async def run(self, task: AgentTask) -> dict[str, Any]:
        """Route task to the appropriate worker based on LLM classification."""
        worker_descriptions = "\n".join(
            f"- {name}: {worker.__doc__ or 'No description'}"
            for name, worker in self.workers.items()
        )

        response = await _client.chat.completions.create(
            model=settings.default_model,
            messages=[
                {
                    "role": "system",
                    "content": f"""You are a task router. Given a task, select the best worker.
Available workers:
{worker_descriptions}

Respond with JSON: {{"worker": "<name>", "reasoning": "<one sentence>"}}""",
                },
                {
                    "role": "user",
                    "content": f"Route this task: {json.dumps(task.input)}",
                },
            ],
            response_format={"type": "json_object"},
            max_tokens=128,
            temperature=0,
        )

        routing = json.loads(response.choices[0].message.content or "{}")
        worker_name = routing.get("worker", "")

        if worker_name not in self.workers:
            raise ValueError(f"Supervisor routed to unknown worker: {worker_name!r}")

        logger.info(
            "supervisor_routed",
            task_id=task.task_id,
            worker=worker_name,
            reasoning=routing.get("reasoning", ""),
        )

        worker = self.workers[worker_name]
        result = await worker.execute(task)

        if result.status == AgentStatus.FAILED:
            raise RuntimeError(f"Worker {worker_name} failed: {result.error}")

        return {"worker": worker_name, "output": result.output, "attempts": result.attempts}
