from pathlib import Path

from agent_harness import Agent, MockModelClient, PermissionPolicy, ToolRegistry, build_builtin_tools, build_default_skills


def test_mock_agent_runs(tmp_path: Path):
    agent = Agent(
        model_client=MockModelClient(),
        tools=ToolRegistry(build_builtin_tools(tmp_path)),
        skills=build_default_skills(),
        permission_policy=PermissionPolicy(auto_approve_safe=True, auto_approve_dangerous=False),
        max_steps=2,
    )
    result = agent.run("hello")
    assert "hello" in result.answer
