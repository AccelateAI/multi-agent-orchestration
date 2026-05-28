import pytest
from core.types import AgentStatus, AgentTask
from agents.base import BaseAgent
from patterns.parallel.fan_out import run_parallel


class EchoAgent(BaseAgent):
    def __init__(self, name: str):
        self.name = name

    async def run(self, task: AgentTask):
        return {"agent": self.name, "input": task.input}


class FailingAgent(BaseAgent):
    name = "failer"

    async def run(self, task: AgentTask):
        raise RuntimeError("intentional failure")


@pytest.mark.asyncio
async def test_parallel_all_succeed():
    agents = [EchoAgent("a"), EchoAgent("b"), EchoAgent("c")]
    result = await run_parallel(agents, shared_input={"query": "test"})
    assert result.status == AgentStatus.SUCCEEDED
    assert len(result.results) == 3
    assert all(r.status == AgentStatus.SUCCEEDED for r in result.results)


@pytest.mark.asyncio
async def test_parallel_partial_failure():
    agents = [EchoAgent("a"), FailingAgent(), EchoAgent("b")]
    result = await run_parallel(agents, shared_input={"query": "test"}, max_retries=0)
    assert result.status == AgentStatus.FAILED
    succeeded = [r for r in result.results if r.status == AgentStatus.SUCCEEDED]
    assert len(succeeded) == 2  # others still complete
