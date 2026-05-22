"""Minimal MCP-to-Tool adapter boundary.

This module intentionally does not implement a full MCP client. It shows how a
client that already knows how to list and call MCP tools can be mapped into the
internal ToolRegistry.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Protocol

from .tool import Tool


@dataclass
class MCPToolSpec:
    """Small MCP tool description used by the adapter."""

    name: str
    description: str
    input_schema: Dict[str, Any]


class MCPClientProtocol(Protocol):
    """Protocol expected by tools_from_mcp_client."""

    def list_tools(self) -> List[MCPToolSpec]:
        """Return tools exposed by an MCP server."""

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        """Call one MCP tool by name."""


def tools_from_mcp_client(client: MCPClientProtocol) -> List[Tool]:
    """Convert MCP tool specs into Agent Harness Tool objects."""
    tools: List[Tool] = []
    for spec in client.list_tools():
        tools.append(
            Tool(
                name=spec.name,
                description=spec.description,
                parameters_schema=spec.input_schema,
                function=_make_mcp_function(client, spec.name),
            )
        )
    return tools


def _make_mcp_function(client: MCPClientProtocol, name: str):
    def call_mcp_tool(**arguments: Any) -> Any:
        return client.call_tool(name, arguments)

    call_mcp_tool.__name__ = f"mcp_{name}"
    return call_mcp_tool
