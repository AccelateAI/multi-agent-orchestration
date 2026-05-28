"""Research worker: synthesizes information from the task input using an LLM."""
from __future__ import annotations

import openai

from agents.base import BaseAgent
from core.config import settings
from core.types import AgentTask

_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)


class ResearcherAgent(BaseAgent):
    """Synthesize and summarize information from provided context or documents."""
    name = "researcher"

    async def run(self, task: AgentTask) -> dict:
        query = task.input.get("query", "")
        context = task.input.get("context", "")

        response = await _client.chat.completions.create(
            model=settings.default_model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise researcher. Synthesize key insights from the provided context. Be concise and factual.",
                },
                {
                    "role": "user",
                    "content": f"Query: {query}\n\nContext:\n{context}",
                },
            ],
            max_tokens=512,
            temperature=0.3,
        )
        return {
            "summary": response.choices[0].message.content,
            "input_tokens": response.usage.prompt_tokens,
            "output_tokens": response.usage.completion_tokens,
        }
