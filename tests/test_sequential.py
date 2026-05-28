import pytest
from unittest.mock import AsyncMock, patch
from core.types import AgentStatus, AgentTask
from agents.base import BaseAgent
from patterns.sequential.pipeline import run_sequential


class EchoAgent(BaseAgent):
    name = "echo"

    async def run(self, task: AgentTask):
        return {"echoed": task.input, "step": self.name}


class FailingAgent(BaseAgent):
    name = "failer"

    async def run(self, task: AgentTask):
        raise RuntimeError("intentional failure")


@pytest.mark.asyncio
async def test_sequential_happy_path():
    agents = [EchoAgent(), EchoAgent()]
    result = await run_sequential(agents, initial_input={"data": "hello"})
    assert result.status == AgentStatus.SUCCEEDED
    assert len(result.results) == 2
    assert result.results[0].status == AgentStatus.SUCCEEDED


@pytest.mark.asyncio
async def test_sequential_aborts_on_failure():
    agents = [EchoAgent(), FailingAgent(), EchoAgent()]
    result = await run_sequential(agents, initial_input={"data": "hello"}, max_retries=0)
    assert result.status == AgentStatus.FAILED
    assert len(result.results) == 2  # third agent never runs


@pytest.mark.asyncio
async def test_sequential_passes_output_forward():
    class CapturingAgent(BaseAgent):
        name = "capture"
        captured: dict | None = None

        async def run(self, task: AgentTask):
            CapturingAgent.captured = task.input
            return {"done": True}

    capture = CapturingAgent()
    agents = [EchoAgent(), capture]
    await run_sequential(agents, initial_input={"data": "hello"})
    assert "previous_output" in CapturingAgent.captured
