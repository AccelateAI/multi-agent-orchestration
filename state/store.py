"""
Agent state persistence — allows long-running pipelines to resume after failure.

Backend: in-memory (dev), SQLite (single-node), Redis (distributed).
"""
from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from typing import Any

from core.config import settings
from core.logging import get_logger
from core.types import AgentResult, AgentStatus, OrchestrationResult

logger = get_logger(__name__)


class StateStore(ABC):
    @abstractmethod
    async def save_run(self, result: OrchestrationResult) -> None: ...

    @abstractmethod
    async def load_run(self, run_id: str) -> OrchestrationResult | None: ...

    @abstractmethod
    async def save_checkpoint(self, run_id: str, step: int, data: Any) -> None: ...

    @abstractmethod
    async def load_checkpoint(self, run_id: str) -> tuple[int, Any] | None: ...


class InMemoryStore(StateStore):
    def __init__(self) -> None:
        self._runs: dict[str, OrchestrationResult] = {}
        self._checkpoints: dict[str, tuple[int, Any]] = {}

    async def save_run(self, result: OrchestrationResult) -> None:
        self._runs[result.run_id] = result

    async def load_run(self, run_id: str) -> OrchestrationResult | None:
        return self._runs.get(run_id)

    async def save_checkpoint(self, run_id: str, step: int, data: Any) -> None:
        self._checkpoints[run_id] = (step, data)

    async def load_checkpoint(self, run_id: str) -> tuple[int, Any] | None:
        return self._checkpoints.get(run_id)


class SQLiteStore(StateStore):
    def __init__(self, path: str | None = None) -> None:
        self.path = path or settings.sqlite_path
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    status TEXT,
                    data TEXT,
                    created_at REAL DEFAULT (unixepoch())
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    run_id TEXT PRIMARY KEY,
                    step INTEGER,
                    data TEXT,
                    updated_at REAL DEFAULT (unixepoch())
                )
            """)

    async def save_run(self, result: OrchestrationResult) -> None:
        data = json.dumps({
            "status": result.status.value,
            "error": result.error,
            "total_duration_s": result.total_duration_s,
            "results": [
                {
                    "task_id": r.task_id,
                    "agent_name": r.agent_name,
                    "status": r.status.value,
                    "output": r.output,
                    "error": r.error,
                    "attempts": r.attempts,
                }
                for r in result.results
            ],
        })
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO runs (run_id, status, data) VALUES (?, ?, ?)",
                (result.run_id, result.status.value, data),
            )

    async def load_run(self, run_id: str) -> OrchestrationResult | None:
        with sqlite3.connect(self.path) as conn:
            row = conn.execute("SELECT data FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if not row:
            return None
        d = json.loads(row[0])
        return OrchestrationResult(
            run_id=run_id,
            status=AgentStatus(d["status"]),
            error=d.get("error"),
            total_duration_s=d.get("total_duration_s", 0),
            results=[
                AgentResult(
                    task_id=r["task_id"],
                    agent_name=r["agent_name"],
                    status=AgentStatus(r["status"]),
                    output=r.get("output"),
                    error=r.get("error"),
                    attempts=r.get("attempts", 1),
                )
                for r in d.get("results", [])
            ],
        )

    async def save_checkpoint(self, run_id: str, step: int, data: Any) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO checkpoints (run_id, step, data) VALUES (?, ?, ?)",
                (run_id, step, json.dumps(data)),
            )

    async def load_checkpoint(self, run_id: str) -> tuple[int, Any] | None:
        with sqlite3.connect(self.path) as conn:
            row = conn.execute(
                "SELECT step, data FROM checkpoints WHERE run_id = ?", (run_id,)
            ).fetchone()
        if not row:
            return None
        return row[0], json.loads(row[1])


def get_state_store() -> StateStore:
    if settings.state_backend == "sqlite":
        return SQLiteStore()
    return InMemoryStore()
