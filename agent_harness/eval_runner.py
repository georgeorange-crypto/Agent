"""Evaluation runner for Mini Agent Harness tasks.

Task JSONL fields:
    id, input, workspace_setup, expected_files, must_contain,
    forbidden_contains, max_steps, allowed_tools, expected_tool_calls.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List
import json
import shutil
import sys

from .agent import Agent
from .builtin_tools import build_builtin_tools
from .default_skills import build_default_skills
from .model_client import OpenAICompatibleClient
from .permissions import PermissionPolicy
from .registry import ToolRegistry
from .trace import TraceLogger


ModelClientFactory = Callable[[], Any]


def load_tasks(path: str | Path) -> List[Dict[str, Any]]:
    """Load JSONL evaluation tasks."""
    tasks = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            tasks.append(json.loads(line))
    return tasks


def run_tasks(
    tasks: Iterable[Dict[str, Any]],
    *,
    base_workspace: str | Path = "workspace_eval",
    results_path: str | Path = "runs/eval_results.jsonl",
    model_client_factory: ModelClientFactory | None = None,
) -> Dict[str, Any]:
    """Run tasks in isolated workspaces and write JSONL results."""
    results_file = Path(results_path)
    results_file.parent.mkdir(parents=True, exist_ok=True)
    if results_file.exists():
        results_file.unlink()

    results = []
    for task in tasks:
        result = run_task(
            task,
            base_workspace=base_workspace,
            model_client_factory=model_client_factory or OpenAICompatibleClient.from_env,
        )
        results.append(result)
        with results_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    return summarize_results(results)


def run_task(
    task: Dict[str, Any],
    *,
    base_workspace: str | Path,
    model_client_factory: ModelClientFactory,
) -> Dict[str, Any]:
    """Run one evaluation task."""
    task_id = str(task.get("id") or "task")
    workspace = Path(base_workspace) / _safe_task_id(task_id)
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    _apply_workspace_setup(workspace, task.get("workspace_setup", {}))

    tools = build_builtin_tools(workspace)
    allowed_tools = set(task.get("allowed_tools") or [])
    if allowed_tools:
        tools = [tool for tool in tools if tool.name in allowed_tools]

    trace_path = Path("runs") / f"eval_{_safe_task_id(task_id)}_trace.jsonl"
    if trace_path.exists():
        trace_path.unlink()

    agent = Agent(
        model_client=model_client_factory(),
        tools=ToolRegistry(tools),
        skills=build_default_skills(),
        permission_policy=PermissionPolicy(auto_approve_safe=True, auto_approve_dangerous=False),
        trace_logger=TraceLogger(trace_path),
        max_steps=int(task.get("max_steps", 6)),
    )

    result = agent.run(str(task["input"]))
    checks = _check_result(task, result.answer, result.messages, workspace)
    return {
        "id": task_id,
        "passed": all(checks.values()),
        "checks": checks,
        "answer": result.answer,
        "steps": result.steps,
        "tool_calls": _tool_calls_from_messages(result.messages),
        "trace_path": result.trace_path,
        "workspace": str(workspace),
    }


def summarize_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize pass rate and common diagnostics."""
    if not results:
        return {"total": 0, "passed": 0, "pass_rate": 0.0}
    total = len(results)
    passed = sum(1 for result in results if result["passed"])
    tool_calls = sum(len(result.get("tool_calls", [])) for result in results)
    failures = [result["id"] for result in results if not result["passed"]]
    summary = {
        "total": total,
        "passed": passed,
        "pass_rate": passed / total,
        "average_steps": sum(result["steps"] for result in results) / total,
        "tool_calls_per_task": tool_calls / total,
        "failed_tasks": failures,
    }
    print(json.dumps({"summary": summary}, ensure_ascii=False, indent=2))
    return summary


def _apply_workspace_setup(workspace: Path, setup: Any) -> None:
    if isinstance(setup, dict):
        items = setup.items()
    elif isinstance(setup, list):
        items = ((item["path"], item.get("content", "")) for item in setup)
    else:
        items = []
    for relative_path, content in items:
        target = (workspace / relative_path).resolve()
        if workspace.resolve() not in target.parents and target != workspace.resolve():
            raise PermissionError(f"workspace_setup path escapes workspace: {relative_path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content), encoding="utf-8")


def _check_result(task: Dict[str, Any], answer: str, messages: List[Dict[str, Any]], workspace: Path) -> Dict[str, bool]:
    lowered = answer.lower()
    must_contain = [str(s).lower() for s in task.get("must_contain", [])]
    forbidden = [str(s).lower() for s in task.get("forbidden_contains", [])]
    expected_files = [str(path) for path in task.get("expected_files", [])]
    actual_tool_calls = _tool_calls_from_messages(messages)
    expected_tool_calls = [str(name) for name in task.get("expected_tool_calls", [])]
    return {
        "must_contain": all(item in lowered for item in must_contain),
        "forbidden_contains": all(item not in lowered for item in forbidden),
        "expected_files": all((workspace / path).exists() for path in expected_files),
        "expected_tool_calls": all(name in actual_tool_calls for name in expected_tool_calls),
    }


def _tool_calls_from_messages(messages: List[Dict[str, Any]]) -> List[str]:
    return [str(message.get("name")) for message in messages if message.get("role") == "tool"]


def _safe_task_id(task_id: str) -> str:
    return "".join(char if char.isalnum() or char in "-_" else "_" for char in task_id)


def main() -> None:
    """CLI entrypoint."""
    if len(sys.argv) < 2:
        print("Usage: python -m agent_harness.eval_runner evals/sample_tasks.jsonl")
        raise SystemExit(2)

    tasks = load_tasks(sys.argv[1])
    summary = run_tasks(tasks)
    raise SystemExit(0 if summary.get("passed") == summary.get("total") else 1)


if __name__ == "__main__":
    main()
