# multi-agent-orchestration

A practical reference for building reliable multi-agent systems in Python. Three battle-tested patterns — supervisor routing, sequential pipeline, and parallel fan-out — with error recovery, state persistence, and the design rationale for when to use each.

Built by [Accelate](https://github.com/AccelateAI) — AI engineering for startups.

---

## Architecture

```mermaid
graph TD
    subgraph Supervisor["Supervisor Pattern"]
        Input1["Task Input"] --> Sup["Supervisor Agent\n(LLM-based router)"]
        Sup -->|classify| Worker1["Researcher Agent"]
        Sup -->|classify| Worker2["Writer Agent"]
        Sup -->|classify| Worker3["Analyst Agent"]
    end

    subgraph Sequential["Sequential Pipeline"]
        S1["Step 1\n(Research)"] -->|output → input| S2["Step 2\n(Write)"]
        S2 -->|output → input| S3["Step 3\n(Review)"]
        S3 --> FinalOut["Final Output"]
    end

    subgraph Parallel["Parallel Fan-out"]
        SharedInput["Shared Input"] --> P1["Agent A"]
        SharedInput --> P2["Agent B"]
        SharedInput --> P3["Agent C"]
        P1 --> Agg["Aggregate Results"]
        P2 --> Agg
        P3 --> Agg
    end

    subgraph State["State Persistence"]
        Run["Pipeline Run"] --> Store["StateStore\n(SQLite / Redis)"]
        Store -->|resume| Run
    end
```

---

## Quick Start

```bash
git clone https://github.com/AccelateAI/multi-agent-orchestration
cd multi-agent-orchestration
pip install ".[dev]"
cp .env.example .env  # add OPENAI_API_KEY
python examples/run_pipeline.py
```

---

## Patterns

### 1. Supervisor (Router) Pattern

The supervisor classifies incoming tasks and routes to the appropriate specialist worker. The supervisor holds no domain knowledge — it only decides who handles the task.

```python
from agents.supervisor.router import SupervisorAgent
from agents.workers.researcher import ResearcherAgent
from agents.workers.writer import WriterAgent

supervisor = SupervisorAgent(workers={
    "researcher": ResearcherAgent(),
    "writer": WriterAgent(),
})

task = AgentTask(input={"query": "Summarize this document", "context": "..."})
result = await supervisor.execute(task)
```

**When to use:** You have multiple specialized agents and need dynamic routing based on task type. The supervisor handles the classification overhead.

### 2. Sequential Pipeline

Execute agents in sequence, passing each agent's output as input to the next. Aborts on failure at any step.

```python
from patterns.sequential.pipeline import run_sequential

result = await run_sequential(
    agents=[ResearcherAgent(), WriterAgent()],
    initial_input={"query": "AI trends 2025", "context": "..."},
)
```

**When to use:** Step N depends on step N-1's output. Examples: research → draft → review, extract → transform → load.

### 3. Parallel Fan-out

Run all agents concurrently on the same input and aggregate results. A semaphore limits concurrency.

```python
from patterns.parallel.fan_out import run_parallel

result = await run_parallel(
    agents=[AgentA(), AgentB(), AgentC()],
    shared_input={"document": "..."},
)
```

**When to use:** Tasks are independent and order doesn't matter. Examples: multi-model comparison, running the same document through multiple analyzers simultaneously.

---

## Error Recovery

All agents inherit from `BaseAgent.execute()` which handles retry with exponential backoff:

```python
result = await agent.execute(task, max_retries=3, base_delay=1.0)
# Retries with delays: 1s, 2s, 4s before giving up
# Returns AgentResult with status=FAILED if all retries exhausted
```

The sequential pipeline aborts on first failure. The parallel fan-out collects all results including failures — your aggregation logic decides what to do.

---

## State Persistence

Persist pipeline runs for debugging and resume-after-crash:

```python
from state.store import SQLiteStore

store = SQLiteStore()

# After a run
await store.save_run(result)

# Checkpoint mid-pipeline (before expensive step)
await store.save_checkpoint(run_id, step=2, data={"intermediate": output})

# Resume
checkpoint = await store.load_checkpoint(run_id)
if checkpoint:
    step, data = checkpoint
    # restart from step N with saved data
```

---

## Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | — | Required for LLM calls |
| `DEFAULT_MODEL` | `gpt-4o-mini` | Model for all agents |
| `MAX_RETRIES` | `3` | Retry attempts per agent on failure |
| `RETRY_BASE_DELAY_S` | `1.0` | Base delay for exponential backoff |
| `STATE_BACKEND` | `memory` | `memory`, `sqlite` |
| `SQLITE_PATH` | `/tmp/agent_state.db` | SQLite state file path |
| `MAX_PARALLEL_AGENTS` | `5` | Semaphore limit for parallel execution |
| `AGENT_TIMEOUT_S` | `60.0` | Per-agent timeout |

---

## Design Decisions

**Why is the supervisor LLM-based instead of rule-based?**

Rule-based routing (`if "summarize" in task: use_researcher`) breaks at the edges. An LLM classifier handles synonyms, ambiguous phrasing, and intent naturally. The trade-off is ~100ms latency and a few tokens per routing decision. For high-throughput systems, cache the routing decision keyed on a normalized task hash.

**Why does BaseAgent.execute() handle retries instead of a wrapper?**

Putting retry logic in the execution boundary means every agent gets it automatically with no boilerplate. Agents implement `run()` with business logic only. The alternative (each agent managing its own retries) leads to inconsistent behavior and duplicated code.

**Why SQLite instead of Redis for the default state backend?**

SQLite requires no infrastructure — it's a file. For single-node deployments (which covers most startups), it's the right default. Redis makes sense when you have multiple workers and need distributed state; add it by implementing `RedisStore(StateStore)` in `state/store.py`.

**Why abort sequential pipelines on failure instead of continuing?**

If step 2 fails, step 3's input is invalid. Continuing produces garbage output with no error signal. The right pattern is: abort, store the run result, fix the failing agent, and replay from the checkpoint.

**Why not LangGraph or CrewAI?**

These are excellent tools, and this repo is not anti-framework. The goal is to show the underlying mechanics so you understand what any framework is doing on your behalf. Once you've read `patterns/sequential/pipeline.py` (50 lines), you'll evaluate LangGraph's abstractions more clearly.

---

## Known Trade-offs

- **No distributed task queue.** Agents run in-process. For long-running background work, add a Celery or RQ queue in front — the patterns stay the same, the execution moves off-process.
- **Supervisor routing has latency.** Each routed task costs an extra LLM call (~100ms). For low-latency paths, use deterministic routing or cache routing decisions.
- **Timeouts are advisory only.** `AGENT_TIMEOUT_S` is not yet wired to an `asyncio.wait_for` wrapper. Add it in `BaseAgent.execute()` if hard timeouts are required.
- **State is not replicated.** SQLite is single-writer. Under concurrent writes, add a lock or switch to Redis/Postgres for distributed state.

---

## Running Tests

```bash
pip install ".[dev]"
pytest tests/
```

---

## License

MIT — use freely, attribution appreciated.

---

*Built by [Accelate](https://github.com/AccelateAI) · Production AI engineering for startups*
