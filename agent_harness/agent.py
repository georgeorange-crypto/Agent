"""
Agent Harness main loop.

This is the core educational implementation.

Key idea:
    Agent = Model + Tools + Skills + Memory + Permission + Trace + Loop

The loop is intentionally simple:
    1. Build system prompt from base rules, selected skills, and memory.
    2. Ask model for next action.
    3. If model calls tools, validate and execute them through the Harness.
    4. Feed tool results back to the model.
    5. Repeat until final answer or max_steps is reached.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
import json
import uuid

from .context import ContextManager
from .memory import JsonlLongTermMemory, ShortTermMemory
from .model_client import OpenAICompatibleClient
from .permissions import PermissionPolicy
from .registry import ToolRegistry
from .skills import SkillRegistry
from .trace import TraceLogger
from .schema import ToolCallRecord, ToolResult


DEFAULT_SYSTEM_PROMPT = """
You are an educational but practical AI Agent running inside a controlled Agent Harness.

Your operating principles:
1. Be useful, honest, and safe.
2. Prefer tool use when external state must be checked, files must be read, or calculations must be exact.
3. Do not pretend that you used a tool if you did not.
4. Before writing files or running commands, reason about the minimum necessary action.
5. If a tool fails, inspect the error and try a smaller or safer step.
6. Keep final answers concise, but include what you did and where artifacts were written.
7. Distinguish facts, assumptions, and tool results.

Concept map:
- Tool: one executable function/action.
- Skill: reusable task method loaded into your instructions.
- MCP: standard way to expose external tools/resources to agents. This mini-framework uses native tools, but can later wrap MCP tools.
- Harness: the runtime around the model: tools, state, memory, permissions, traces, and evals.
- A2A/ACP: protocols for agent-to-agent collaboration. This mini-framework leaves a clean boundary to add them later.
""".strip()


@dataclass
class AgentRunResult:
    """Final result of one agent run."""

    answer: str
    steps: int
    messages: List[Dict[str, Any]]
    trace_path: str


class Agent:
    """Minimal but real Agent Harness."""

    def __init__(
        self,
        *,
        model_client: OpenAICompatibleClient,
        tools: ToolRegistry,
        skills: SkillRegistry | None = None,
        permission_policy: PermissionPolicy | None = None,
        trace_logger: TraceLogger | None = None,
        short_memory: ShortTermMemory | None = None,
        long_memory: JsonlLongTermMemory | None = None,
        context_manager: ContextManager | None = None,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_steps: int = 8,
        temperature: float = 0.2,
    ):
        self.model_client = model_client
        self.tools = tools
        self.skills = skills or SkillRegistry()
        self.permission_policy = permission_policy or PermissionPolicy.from_env()
        self.trace = trace_logger or TraceLogger(Path("runs") / f"trace-{uuid.uuid4().hex[:8]}.jsonl")
        self.short_memory = short_memory or ShortTermMemory()
        self.long_memory = long_memory
        self.context_manager = context_manager or ContextManager()
        self.system_prompt = system_prompt
        self.max_steps = max_steps
        self.temperature = temperature

    def run(self, user_task: str) -> AgentRunResult:
        """Run the agent loop until final answer or max_steps."""
        self.trace.log("run_start", user_task=user_task, tools=self.tools.names())

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": self._build_system_prompt(user_task)},
            {"role": "user", "content": user_task},
        ]

        final_answer = ""
        for step in range(1, self.max_steps + 1):
            model_messages = self.context_manager.prepare_messages(messages, user_task)
            self.trace.log(
                "model_request",
                step=step,
                message_count=len(model_messages),
                context_chars=self.context_manager.estimate_message_chars(model_messages),
            )
            response = self.model_client.chat(
                messages=model_messages,
                tools=self.tools.openai_tools(),
                temperature=self.temperature,
            )
            self.trace.log(
                "model_response",
                step=step,
                content=response.content,
                tool_calls=response.tool_calls,
            )

            assistant_message = dict(response.raw_message)
            # Ensure required role exists for providers that omit it.
            assistant_message.setdefault("role", "assistant")
            messages.append(assistant_message)

            if response.tool_calls:
                for record in self._parse_tool_calls(response.tool_calls):
                    result = self._execute_tool_call(record)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": record.call_id,
                            "name": record.name,
                            "content": self.context_manager.tool_result_message(record.name, record.arguments, result),
                        }
                    )
                continue

            final_answer = response.content.strip()
            self.short_memory.add(f"Task: {user_task}\nAnswer: {final_answer[:500]}")
            self.trace.log("run_end", status="completed", steps=step, answer=final_answer)
            return AgentRunResult(
                answer=final_answer,
                steps=step,
                messages=messages,
                trace_path=str(self.trace.path),
            )

        final_answer = "Reached max_steps before a final answer. Inspect trace for details."
        self.trace.log("run_end", status="max_steps", steps=self.max_steps, answer=final_answer)
        return AgentRunResult(
            answer=final_answer,
            steps=self.max_steps,
            messages=messages,
            trace_path=str(self.trace.path),
        )

    def _build_system_prompt(self, user_task: str) -> str:
        parts = [self.system_prompt]

        skill_text = self.skills.render_selected(user_task)
        if skill_text:
            parts.append("Relevant skills loaded for this task:\n" + skill_text)

        short_memory_text = self.short_memory.render()
        if short_memory_text:
            parts.append("Recent short-term memory:\n" + short_memory_text)

        if self.long_memory:
            memories = self.long_memory.search(user_task, limit=5)
            if memories:
                parts.append("Potentially relevant long-term memory:\n" + "\n".join(f"- {m}" for m in memories))

        return "\n\n".join(parts)

    def _parse_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> List[ToolCallRecord]:
        records: List[ToolCallRecord] = []
        for idx, call in enumerate(tool_calls):
            call_id = call.get("id") or f"call_{idx}"
            function = call.get("function") or {}
            name = function.get("name") or call.get("name")
            raw_args = function.get("arguments") or call.get("arguments") or "{}"
            if not name:
                self.trace.log("tool_parse_error", call=call, error="missing tool name")
                continue
            try:
                arguments = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError as exc:
                self.trace.log("tool_parse_error", call=call, error=f"invalid json arguments: {exc}")
                arguments = {}
            records.append(ToolCallRecord(call_id=call_id, name=name, arguments=arguments))
        return records

    def _execute_tool_call(self, record: ToolCallRecord) -> ToolResult:
        self.trace.log("tool_call_start", call_id=record.call_id, name=record.name, arguments=record.arguments)

        if record.name not in self.tools:
            result = ToolResult(ok=False, content=None, error=f"Unknown tool: {record.name}")
            self.trace.log("tool_call_end", call_id=record.call_id, result=result.to_json_text())
            return result

        tool = self.tools.get(record.name)
        decision = self.permission_policy.check(tool, record.arguments)
        self.trace.log(
            "permission_decision",
            call_id=record.call_id,
            tool=record.name,
            allowed=decision.allowed,
            reason=decision.reason,
        )
        if not decision.allowed:
            result = ToolResult(ok=False, content=None, error=f"Permission denied: {decision.reason}")
            self.trace.log("tool_call_end", call_id=record.call_id, result=result.to_json_text())
            return result

        result = tool.run(record.arguments)
        self.trace.log("tool_call_end", call_id=record.call_id, result=result.to_json_text())
        return result
