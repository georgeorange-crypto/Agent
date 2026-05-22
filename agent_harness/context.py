"""Context management and simple state summaries for long-running agents."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List
import json

from .schema import ToolResult


@dataclass
class StateSummary:
    """Compact summary of important run state."""

    objective: str = ""
    completed_actions: List[str] = field(default_factory=list)
    important_facts: List[str] = field(default_factory=list)
    files_changed: List[str] = field(default_factory=list)
    open_questions: List[str] = field(default_factory=list)
    next_step: str = ""

    def render(self) -> str:
        """Render the summary as model-readable text."""
        sections = [f"Objective: {self.objective or 'unknown'}"]
        sections.append(_render_list("Completed actions", self.completed_actions))
        sections.append(_render_list("Important facts", self.important_facts))
        sections.append(_render_list("Files changed", self.files_changed))
        sections.append(_render_list("Open questions", self.open_questions))
        if self.next_step:
            sections.append(f"Next step: {self.next_step}")
        return "\n".join(section for section in sections if section)


class ContextManager:
    """Keeps model messages compact while preserving useful state."""

    def __init__(
        self,
        *,
        max_context_chars: int = 24000,
        keep_recent_messages: int = 8,
        max_tool_result_chars: int = 6000,
    ):
        self.max_context_chars = max_context_chars
        self.keep_recent_messages = keep_recent_messages
        self.max_tool_result_chars = max_tool_result_chars
        self.state = StateSummary()

    def estimate_message_chars(self, messages: List[Dict[str, Any]]) -> int:
        """Estimate serialized message size in characters."""
        return len(json.dumps(messages, ensure_ascii=False, default=str))

    def tool_result_message(self, tool_name: str, arguments: Dict[str, Any], result: ToolResult) -> str:
        """Record and serialize a tool result for the model message list."""
        self.record_tool_result(tool_name, arguments, result)
        text = result.to_json_text()
        if len(text) <= self.max_tool_result_chars:
            return text
        return text[: self.max_tool_result_chars] + "\n...[truncated tool result; full result remains in trace]"

    def record_tool_result(self, tool_name: str, arguments: Dict[str, Any], result: ToolResult) -> None:
        """Update state summary from a tool result without using a model."""
        action = f"{tool_name}({', '.join(sorted(arguments.keys()))})"
        _append_unique(self.state.completed_actions, action, limit=20)
        if not result.ok:
            _append_unique(self.state.open_questions, f"{tool_name} failed: {result.error}", limit=10)
            self.state.next_step = "Inspect the most recent tool error and try a smaller step."
            return

        content = result.content
        if isinstance(content, dict):
            for key in ("written", "path"):
                value = content.get(key)
                if isinstance(value, str):
                    _append_unique(self.state.files_changed, value, limit=20)
            if "result" in content:
                _append_unique(self.state.important_facts, f"{tool_name} result: {content['result']}", limit=20)
        elif isinstance(content, str):
            snippet = content.strip().replace("\n", " ")[:160]
            if snippet:
                _append_unique(self.state.important_facts, f"{tool_name} returned: {snippet}", limit=20)
        self.state.next_step = "Continue from the latest tool result."

    def prepare_messages(self, messages: List[Dict[str, Any]], objective: str) -> List[Dict[str, Any]]:
        """Return messages trimmed to the configured context budget."""
        self.state.objective = objective
        if self.estimate_message_chars(messages) <= self.max_context_chars:
            return messages

        if not messages:
            return messages

        system_message = messages[0]
        recent = messages[-self.keep_recent_messages :] if self.keep_recent_messages else []
        summary_message = {
            "role": "system",
            "content": "State summary preserved during context compression:\n" + self.state.render(),
        }
        compressed = [system_message, summary_message, *recent]
        if len(messages) > 1 and messages[1].get("role") == "user" and messages[1] not in compressed:
            compressed.insert(1, messages[1])
        return compressed


def _append_unique(items: List[str], value: str, *, limit: int) -> None:
    if value and value not in items:
        items.append(value)
    if len(items) > limit:
        del items[:-limit]


def _render_list(title: str, items: List[str]) -> str:
    if not items:
        return ""
    return title + ":\n" + "\n".join(f"- {item}" for item in items)
