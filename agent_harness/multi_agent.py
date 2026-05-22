"""Small multi-agent orchestration skeleton."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Tuple

from .agent import Agent
from .trace import TraceLogger


@dataclass
class TaskResult:
    """Result returned by a named worker."""

    worker_name: str
    answer: str
    trace_path: str = ""
    artifacts: List[str] = field(default_factory=list)


class AgentWorker:
    """Wrap an Agent with a stable worker name."""

    def __init__(self, name: str, agent: Agent, artifacts: Iterable[str] | None = None):
        self.name = name
        self.agent = agent
        self.artifacts = list(artifacts or [])

    def run(self, task: str) -> TaskResult:
        """Run the wrapped agent and return a TaskResult."""
        result = self.agent.run(task)
        return TaskResult(
            worker_name=self.name,
            answer=result.answer,
            trace_path=result.trace_path,
            artifacts=list(self.artifacts),
        )


class ManagerAgent:
    """Route tasks to named workers using simple keyword rules."""

    def __init__(
        self,
        workers: Iterable[AgentWorker],
        *,
        routes: Iterable[Tuple[str, str]] | None = None,
        trace_logger: TraceLogger | None = None,
    ):
        self.workers: Dict[str, AgentWorker] = {worker.name: worker for worker in workers}
        self.routes = list(routes or [])
        self.trace = trace_logger

    def route(self, task: str) -> str:
        """Return the worker name selected for a task."""
        lowered = task.lower()
        for keyword, worker_name in self.routes:
            if keyword.lower() in lowered and worker_name in self.workers:
                return worker_name
        if "CodingAgent" in self.workers:
            return "CodingAgent"
        return next(iter(self.workers))

    def run(self, task: str) -> TaskResult:
        """Route and run one task, returning clear failures."""
        worker_name = self.route(task)
        if self.trace:
            self.trace.log("manager_route", task=task, worker=worker_name)
        try:
            return self.workers[worker_name].run(task)
        except Exception as exc:  # noqa: BLE001 - manager should surface worker failures
            if self.trace:
                self.trace.log("worker_failure", worker=worker_name, error=str(exc))
            return TaskResult(worker_name=worker_name, answer=f"Worker failed: {type(exc).__name__}: {exc}")
