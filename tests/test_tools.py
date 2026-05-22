from pathlib import Path

from agent_harness.builtin_tools import build_builtin_tools
from agent_harness.registry import ToolRegistry


def test_calculate(tmp_path: Path):
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("calculate").run({"expression": "2+3*4"})
    assert result.ok
    assert result.content["result"] == 14


def test_workspace_write_and_read(tmp_path: Path):
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    write = registry.get("write_text").run({"path": "a/b.txt", "content": "hello"})
    assert write.ok
    read = registry.get("read_text").run({"path": "a/b.txt"})
    assert read.ok
    assert read.content == "hello"


def test_workspace_escape_blocked(tmp_path: Path):
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("read_text").run({"path": "../secret.txt"})
    assert not result.ok
    assert "PermissionError" in result.error


def test_read_text_range(tmp_path: Path):
    (tmp_path / "notes.md").write_text("one\ntwo\nthree\n", encoding="utf-8")
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("read_text_range").run({"path": "notes.md", "start_line": 2, "end_line": 3})
    assert result.ok
    assert result.content["content"] == "two\nthree"
    assert result.content["total_lines"] == 3


def test_replace_text_succeeds_exactly_once(tmp_path: Path):
    (tmp_path / "code.py").write_text("return a - b\n", encoding="utf-8")
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("replace_text").run(
        {"path": "code.py", "old": "a - b", "new": "a + b", "expected_replacements": 1}
    )
    assert result.ok
    assert (tmp_path / "code.py").read_text(encoding="utf-8") == "return a + b\n"


def test_replace_text_refuses_zero_matches(tmp_path: Path):
    (tmp_path / "code.py").write_text("return a + b\n", encoding="utf-8")
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("replace_text").run({"path": "code.py", "old": "missing", "new": "x"})
    assert not result.ok
    assert "expected 1, found 0" in result.error


def test_replace_text_refuses_too_many_matches(tmp_path: Path):
    (tmp_path / "code.py").write_text("x = 1\nx = 2\n", encoding="utf-8")
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("replace_text").run({"path": "code.py", "old": "x", "new": "y"})
    assert not result.ok
    assert "expected 1, found 2" in result.error


def test_append_text(tmp_path: Path):
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    result = registry.get("append_text").run({"path": "log.md", "content": "hello\n"})
    assert result.ok
    assert (tmp_path / "log.md").read_text(encoding="utf-8") == "hello\n"


def test_git_tools_fail_gracefully_outside_repo(tmp_path: Path):
    registry = ToolRegistry(build_builtin_tools(tmp_path))
    status = registry.get("git_status").run({})
    diff = registry.get("git_diff").run({})
    assert status.ok
    assert status.content["ok"] is False
    assert diff.ok
    assert diff.content["ok"] is False
