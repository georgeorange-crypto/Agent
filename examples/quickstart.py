"""
Quickstart demo.

Before running:
    export MODEL_API_KEY="your-key"
    export MODEL_BASE_URL="https://api.openai.com/v1"  # or another OpenAI-compatible endpoint
    export MODEL_NAME="your-model-name"

Then:
    python examples/quickstart.py

The agent will use tools to calculate and write a file in ./workspace.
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

    agent = Agent(
        model_client=OpenAICompatibleClient.from_env(),
        tools=ToolRegistry(build_builtin_tools(workspace)),
        skills=build_default_skills(),
        permission_policy=PermissionPolicy(auto_approve_safe=True, auto_approve_dangerous=False),
        trace_logger=TraceLogger("runs/quickstart_trace.jsonl"),
        max_steps=8,
    )

    result = agent.run(
        "请计算 23*47+19 的结果，然后把结果和计算过程写入 workspace 里的 result.md。最后告诉我文件路径。"
    )
    print("\n=== Final Answer ===")
    print(result.answer)
    print(f"\nTrace: {result.trace_path}")


if __name__ == "__main__":
    main()
