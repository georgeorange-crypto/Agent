"""Tool registry for Agent Harness."""
from __future__ import annotations

from typing import Dict, Iterable, List

from .tool import Tool


class ToolRegistry:
    """
    Stores tools by name and exposes OpenAI-compatible tool schemas.

    Keeping tools in a registry gives the Harness a single place to:
    - validate whether a requested tool exists
    - inspect dangerous tools
    - export schemas to the model
    - add/remove tools for different agents
    """

    def __init__(self, tools: Iterable[Tool] | None = None):
        self._tools: Dict[str, Tool] = {}
        for tool in tools or []:
            self.add(tool)

    def add(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Duplicate tool name: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        return self._tools[name]

    def names(self) -> List[str]:
        return sorted(self._tools.keys())

    def openai_tools(self) -> List[dict]:
        return [tool.spec().to_openai_tool() for tool in self._tools.values()]

    def __contains__(self, name: str) -> bool:
        return name in self._tools
