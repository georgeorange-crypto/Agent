# Multi-Agent Skeleton

`agent_harness.multi_agent` provides a small local orchestration model:

- `AgentWorker` wraps an `Agent` with a stable worker name.
- `ManagerAgent` routes tasks to workers using keyword rules.
- `TaskResult` records worker name, answer, trace path, and artifacts.

The design keeps agent-to-agent messages explicit and logged. It does not add a
network protocol or concurrency yet. A future A2A/ACP layer could replace the
local `AgentWorker.run(task)` call with a remote message exchange.
