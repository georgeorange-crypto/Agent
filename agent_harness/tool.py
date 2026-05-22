"""
Tool abstraction.

A Tool is the smallest executable action an Agent can call.
It is deliberately similar to OpenAI function calling / Anthropic tool use:
- name: stable identifier used by the model
- description: natural-language instruction for when to use it
- parameters_schema: JSON schema for arguments
- function: normal Python function that actually performs the action
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
import traceback

from .schema import ToolResult, ToolSpec, JsonDict


@dataclass
class Tool:
    """A callable capability exposed to the model."""

    name: str
    description: str
    parameters_schema: JsonDict
    function: Callable[..., Any]
    dangerous: bool = False
    timeout_seconds: Optional[int] = None

    def spec(self) -> ToolSpec:
        """Return model-facing tool specification."""
        return ToolSpec(
            name=self.name,
            description=self.description,
            parameters=self.parameters_schema,
        )

    def run(self, arguments: Dict[str, Any]) -> ToolResult:
        """
        Execute the underlying Python function safely.

        We catch exceptions and return them as structured ToolResult objects.
        This is important because the agent loop should continue receiving
        error information instead of crashing silently.
        """
        try:
            value = self.function(**arguments)
            return ToolResult(ok=True, content=value)
        except Exception as exc:  # noqa: BLE001 - educational framework
            return ToolResult(
                ok=False,
                content=None,
                error=f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=3)}",
            )
