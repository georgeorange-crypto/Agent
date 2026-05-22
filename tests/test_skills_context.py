from pathlib import Path

import pytest

from agent_harness.context import ContextManager
from agent_harness.schema import ToolResult
from agent_harness.skills import SkillRegistry


def test_load_skills_from_directory_and_priority(tmp_path: Path):
    (tmp_path / "a.md").write_text(
        '---\nname: "Low"\ndescription: "low"\ntriggers: ["task"]\npriority: 1\n---\nDo low.\n',
        encoding="utf-8",
    )
    (tmp_path / "b.md").write_text(
        '---\nname: "High"\ndescription: "high"\ntriggers: ["task"]\npriority: 5\n---\nDo high.\n',
        encoding="utf-8",
    )
    registry = SkillRegistry.from_directory(tmp_path)
    assert [skill.name for skill in registry.select("task", limit=2)] == ["High", "Low"]


def test_malformed_skill_file_gives_clear_error(tmp_path: Path):
    (tmp_path / "bad.md").write_text("---\nname: Bad\nNo closing delimiter", encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed skill file"):
        SkillRegistry.from_directory(tmp_path)


def test_context_truncates_tool_result_and_summarizes():
    manager = ContextManager(max_context_chars=120, keep_recent_messages=1, max_tool_result_chars=20)
    text = manager.tool_result_message("read_text", {"path": "a.txt"}, ToolResult(ok=True, content="x" * 100))
    assert "truncated tool result" in text
    messages = [
        {"role": "system", "content": "system"},
        {"role": "user", "content": "objective"},
        {"role": "tool", "content": "x" * 300},
    ]
    compressed = manager.prepare_messages(messages, "objective")
    assert any("State summary" in message["content"] for message in compressed)
