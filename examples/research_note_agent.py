"""
Research-note demo.

This demo creates a local text file, then asks the agent to read it and produce
an academic-style note. It shows how a Skill changes the agent's behavior.
"""
from pathlib import Path

from agent_harness import (
    Agent,
    OpenAICompatibleClient,
    PermissionPolicy,
    ToolRegistry,
    TraceLogger,
    build_builtin_tools,
    build_default_skills,
)


def main() -> None:
    workspace = Path("workspace")
    workspace.mkdir(exist_ok=True)
    (workspace / "agent_notes.md").write_text(
        """
# Agent Harness Notes

An Agent Harness is the runtime around a model. It usually includes tools,
state, memory, permissions, sandboxing, tracing, evaluation, and recovery.
A Tool is a single executable action. A Skill is a reusable procedure or
instruction pack. MCP standardizes agent-to-tool connections. A2A targets
agent-to-agent interoperability.
""".strip(),
        encoding="utf-8",
    )

    agent = Agent(
        model_client=OpenAICompatibleClient.from_env(),
        tools=ToolRegistry(build_builtin_tools(workspace)),
        skills=build_default_skills(),
        permission_policy=PermissionPolicy(auto_approve_safe=True, auto_approve_dangerous=False),
        trace_logger=TraceLogger("runs/research_note_trace.jsonl"),
        max_steps=8,
    )

    result = agent.run("阅读 agent_notes.md，写一份中文调研笔记，说明 Agent Harness 的含义和组成。")
    print(result.answer)
    print(f"\nTrace: {result.trace_path}")


if __name__ == "__main__":
    main()
