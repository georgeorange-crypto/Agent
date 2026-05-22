"""Permission gate for risky actions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict
import os
import sys

from .tool import Tool


@dataclass
class PermissionDecision:
    allowed: bool
    reason: str


class PermissionPolicy:
    """
    Simple permission policy.

    Production agents must not freely execute every action the model suggests.
    This policy demonstrates three levels:
    - safe tools: allowed automatically
    - dangerous tools: require approval unless auto_approve_dangerous=True
    - denied tools: blocked by name
    """

    def __init__(self, *, auto_approve_safe: bool = True, auto_approve_dangerous: bool = False):
        self.auto_approve_safe = auto_approve_safe
        self.auto_approve_dangerous = auto_approve_dangerous
        self.denied_tools: set[str] = set()

    @classmethod
    def from_env(cls) -> "PermissionPolicy":
        """Create policy from environment variables."""
        return cls(
            auto_approve_safe=os.getenv("AGENT_AUTO_APPROVE_SAFE", "1") == "1",
            auto_approve_dangerous=os.getenv("AGENT_AUTO_APPROVE_DANGEROUS", "0") == "1",
        )

    def deny_tool(self, name: str) -> None:
        self.denied_tools.add(name)

    def check(self, tool: Tool, arguments: Dict[str, Any]) -> PermissionDecision:
        if tool.name in self.denied_tools:
            return PermissionDecision(False, f"Tool {tool.name!r} is explicitly denied.")

        if not tool.dangerous:
            if self.auto_approve_safe:
                return PermissionDecision(True, "Safe tool auto-approved.")
            return self._ask_user(tool, arguments)

        if self.auto_approve_dangerous:
            return PermissionDecision(True, "Dangerous tool auto-approved by configuration.")

        return self._ask_user(tool, arguments)

    def _ask_user(self, tool: Tool, arguments: Dict[str, Any]) -> PermissionDecision:
        """Ask the user in terminal before executing a risky tool."""
        if not sys.stdin.isatty():
            return PermissionDecision(False, "Permission required but no interactive terminal is available.")

        print("\n[Permission required]")
        print(f"Tool: {tool.name}")
        print(f"Dangerous: {tool.dangerous}")
        print(f"Arguments: {arguments}")
        answer = input("Allow this tool call? Type 'yes' to allow: ").strip().lower()
        if answer == "yes":
            return PermissionDecision(True, "Approved by user.")
        return PermissionDecision(False, "Denied by user.")
