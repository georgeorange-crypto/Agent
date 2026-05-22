"""Mini Agent Harness: an educational but working Agent framework."""

from .agent import Agent, AgentRunResult
from .builtin_tools import build_builtin_tools
from .context import ContextManager, StateSummary
from .default_skills import build_default_skills
from .mcp_adapter import MCPToolSpec, tools_from_mcp_client
from .model_client import OpenAICompatibleClient, MockModelClient, MockToolCallingModelClient
from .multi_agent import AgentWorker, ManagerAgent, TaskResult
from .permissions import PermissionPolicy
from .registry import ToolRegistry
from .trace import TraceLogger

__all__ = [
    "Agent",
    "AgentRunResult",
    "AgentWorker",
    "ContextManager",
    "MCPToolSpec",
    "ManagerAgent",
    "OpenAICompatibleClient",
    "MockModelClient",
    "MockToolCallingModelClient",
    "PermissionPolicy",
    "StateSummary",
    "TaskResult",
    "ToolRegistry",
    "TraceLogger",
    "build_builtin_tools",
    "build_default_skills",
    "tools_from_mcp_client",
]
