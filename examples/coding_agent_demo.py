"""
Coding-agent demo.

This demo creates a tiny Python file with a bug, then asks the agent to inspect
and fix it. The run_shell tool is dangerous and will ask for permission unless
AGENT_AUTO_APPROVE_DANGEROUS=1 is set.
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
    workspace = Path("workspace_code")
    workspace.mkdir(exist_ok=True)
    (workspace / "math_utils.py").write_text(
        """
def add(a, b):
    return a - b

if __name__ == "__main__":
    assert add(2, 3) == 5
    print("ok")
""".strip(),
        encoding="utf-8",
    )

    agent = Agent(
        model_client=OpenAICompatibleClient.from_env(),
        tools=ToolRegistry(build_builtin_tools(workspace)),
        skills=build_default_skills(),
        permission_policy=PermissionPolicy(auto_approve_safe=True, auto_approve_dangerous=False),
        trace_logger=TraceLogger("runs/coding_agent_trace.jsonl"),
        max_steps=10,
    )

    result = agent.run(
        "这个仓库里有一个 Python bug。请先检查文件，再做最小修改，最后运行 python math_utils.py 验证。"
    )
    print(result.answer)
    print(f"\nTrace: {result.trace_path}")


if __name__ == "__main__":
    main()
