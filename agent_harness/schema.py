"""
Core schema objects for Mini Agent Harness.

This file intentionally uses Python dataclasses instead of heavy frameworks.
The goal is to make the framework easy to read, modify, and debug.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import json


JsonDict = Dict[str, Any]


def utc_now_iso() -> str:
    """Return a timezone-aware UTC timestamp for trace logs."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ToolSpec:
    """
    Model-facing description of a tool.

    OpenAI-compatible chat-completions APIs expect each tool to be represented
    as a JSON schema. Example:

        {
          "type": "function",
          "function": {
            "name": "read_text",
            "description": "Read a text file inside the workspace",
            "parameters": {...}
          }
        }
    """

    name: str
    description: str
    parameters: JsonDict

    def to_openai_tool(self) -> JsonDict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class ToolResult:
    """Result returned by a tool execution."""

    ok: bool
    content: Any
    error: Optional[str] = None

    def to_json_text(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


@dataclass
class ToolCallRecord:
    """Internal record of one model-requested tool call."""

    call_id: str
    name: str
    arguments: JsonDict


@dataclass
class TraceEvent:
    """
    A single trace event written to JSONL.

    Tracing is one of the most important differences between a toy demo and an
    actual Agent Harness. When an agent fails, the trace tells you whether the
    failure came from planning, tool selection, bad arguments, tool execution,
    permission denial, or final answer synthesis.
    """

    type: str
    data: JsonDict = field(default_factory=dict)
    ts: str = field(default_factory=utc_now_iso)

    def to_json_text(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)
