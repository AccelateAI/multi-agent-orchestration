"""Writer worker: drafts content from structured research output."""
from __future__ import annotations

import openai

from agents.base import BaseAgent
from core.config import settings
from core.types import AgentTask

_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)


class WriterAgent(BaseAgent):
    """Draft clear, structured content from research summaries or outlines."""
    name = "writer"

    async def run(self, task: AgentTask) -> dict:
        content_type = task.input.get("type", "blog post")
        research = task.input.get("research", "")
        tone = task.input.get("tone", "professional")

        response = await _client.chat.completions.create(
            model=settings.default_model,
            messages=[
                {
                    "role": "system",
                    "content": f"You are an expert content writer. Write {tone} {content_type}s based on research summaries. Structure clearly with headers.",
                },
                {
                    "role": "user",
                    "content": f"Research:\n{research}\n\nWrite a {content_type} based on this research.",
                },
            ],
            max_tokens=1024,
            temperature=0.7,
        )
        return {
            "content": response.choices[0].message.content,
            "content_type": content_type,
            "input_tokens": response.usage.prompt_tokens,
            "output_tokens": response.usage.completion_tokens,
        }
