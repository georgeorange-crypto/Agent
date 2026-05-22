from pathlib import Path

from agent_harness import Agent, MockToolCallingModelClient, PermissionPolicy, ToolRegistry, build_builtin_tools
from agent_harness.eval_runner import run_task
from agent_harness.mcp_adapter import MCPToolSpec, tools_from_mcp_client
from agent_harness.multi_agent import AgentWorker, ManagerAgent
from agent_harness.trace import TraceLogger
from agent_harness.trace_analyzer import analyze_trace
from examples.lab_report_agent import build_report, collect_worklogs, generate_simple_index, write_report
from examples.paper_reading_agent import build_research_note_from_markdown


def test_mock_tool_call_execution_through_agent_loop(tmp_path: Path):
    call = MockToolCallingModelClient.tool_call("calculate", {"expression": "2+2"})
    agent = Agent(
        model_client=MockToolCallingModelClient([{"tool_calls": [call]}, {"content": "The result is 4"}]),
        tools=ToolRegistry(build_builtin_tools(tmp_path)),
        permission_policy=PermissionPolicy(auto_approve_safe=True, auto_approve_dangerous=False),
        trace_logger=TraceLogger(tmp_path / "trace.jsonl"),
        max_steps=3,
    )
    result = agent.run("calculate")
    assert result.answer == "The result is 4"
    assert any(message.get("name") == "calculate" for message in result.messages)


def test_eval_expected_file_and_tool_call(tmp_path: Path):
    call = MockToolCallingModelClient.tool_call("write_text", {"path": "out.txt", "content": "done"})
    task = {
        "id": "write",
        "input": "write file",
        "expected_files": ["out.txt"],
        "expected_tool_calls": ["write_text"],
        "must_contain": ["done"],
    }
    result = run_task(
        task,
        base_workspace=tmp_path / "eval",
        model_client_factory=lambda: MockToolCallingModelClient([{"tool_calls": [call]}, {"content": "done"}]),
    )
    assert result["passed"]


def test_trace_analyzer_summarizes_tool_failure(tmp_path: Path):
    trace = TraceLogger(tmp_path / "trace.jsonl")
    trace.log("model_request", step=1)
    trace.log("tool_call_start", call_id="1", name="read_text")
    trace.log("tool_call_end", call_id="1", result='{"ok": false}')
    trace.log("run_end", status="completed", steps=1)
    summary = analyze_trace(tmp_path / "trace.jsonl")
    assert summary["model_calls"] == 1
    assert summary["tool_failures"] == ["1"]


def test_fake_mcp_tool_registered_and_callable():
    class FakeMCPClient:
        def list_tools(self):
            return [
                MCPToolSpec(
                    name="echo",
                    description="Echo text",
                    input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
                )
            ]

        def call_tool(self, name, arguments):
            return {"name": name, "text": arguments["text"]}

    tool = tools_from_mcp_client(FakeMCPClient())[0]
    result = tool.run({"text": "hi"})
    assert result.ok
    assert result.content["text"] == "hi"


def test_mcp_errors_become_structured_tool_errors():
    class FailingMCPClient:
        def list_tools(self):
            return [MCPToolSpec(name="fail", description="Fail", input_schema={"type": "object"})]

        def call_tool(self, name, arguments):
            raise RuntimeError("boom")

    result = tools_from_mcp_client(FailingMCPClient())[0].run({})
    assert not result.ok
    assert "boom" in result.error


def test_manager_routes_by_keyword(tmp_path: Path):
    coding_agent = Agent(
        model_client=MockToolCallingModelClient([{"content": "coded"}]),
        tools=ToolRegistry(build_builtin_tools(tmp_path)),
        permission_policy=PermissionPolicy(),
        trace_logger=TraceLogger(tmp_path / "coding.jsonl"),
    )
    report_agent = Agent(
        model_client=MockToolCallingModelClient([{"content": "reported"}]),
        tools=ToolRegistry(build_builtin_tools(tmp_path)),
        permission_policy=PermissionPolicy(),
        trace_logger=TraceLogger(tmp_path / "report.jsonl"),
    )
    manager = ManagerAgent(
        [AgentWorker("CodingAgent", coding_agent), AgentWorker("ReportAgent", report_agent)],
        routes=[("report", "ReportAgent")],
    )
    result = manager.run("make a report")
    assert result.worker_name == "ReportAgent"
    assert result.trace_path


def test_lab_report_generation(tmp_path: Path):
    (tmp_path / "worklogs").mkdir()
    (tmp_path / "worklogs" / "2026-05-20.md").write_text(
        "- Finished tests\n- Evidence: tests/test_tools.py\n- Next: run pytest\n",
        encoding="utf-8",
    )
    (tmp_path / "worklogs" / "2026-05-21.md").write_text("- Blocker: missing auth\n", encoding="utf-8")
    logs = collect_worklogs(tmp_path, "2026-05-20", "2026-05-21")
    report = build_report(logs, "Weekly Summary")
    write_report(tmp_path, "reports/weekly/2026-W21-summary.md", report)
    index = generate_simple_index(tmp_path)
    assert "Finished tests" in report
    assert "2026-W21-summary" in index.read_text(encoding="utf-8")


def test_paper_note_sections_and_missing_file(tmp_path: Path):
    (tmp_path / "papers_md").mkdir()
    (tmp_path / "papers_md" / "paper.md").write_text(
        "Problem: agents need state\nMethod: compact summaries\nExperiment: trace check\n",
        encoding="utf-8",
    )
    note = build_research_note_from_markdown(tmp_path, "papers_md/paper.md")
    assert "## Problem" in note
    assert "## Next experiments" in note
    missing = build_research_note_from_markdown(tmp_path, "papers_md/missing.md")
    assert "Source file missing" in missing
    assert "No claims were generated" in missing
