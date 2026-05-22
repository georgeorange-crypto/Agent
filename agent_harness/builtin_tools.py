"""Built-in tools for the Mini Agent Harness."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
import ast
import operator
import shlex
import subprocess

from .tool import Tool


class Workspace:
    """
    Restricts file operations to a workspace directory.

    This is a basic safety measure. The model should not be allowed to read or
    write arbitrary paths on your computer.
    """

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative_path: str) -> Path:
        path = (self.root / relative_path).resolve()
        if self.root not in path.parents and path != self.root:
            raise PermissionError(f"Path escapes workspace: {relative_path}")
        return path


def _safe_calculate(expression: str) -> float:
    """
    Evaluate a math expression using AST, not eval().

    Allowed: +, -, *, /, //, %, **, unary +/- and parentheses.
    """
    allowed_binops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    allowed_unary = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in allowed_binops:
            return allowed_binops[type(node.op)](visit(node.left), visit(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_unary:
            return allowed_unary[type(node.op)](visit(node.operand))
        raise ValueError(f"Unsupported expression node: {ast.dump(node)}")

    tree = ast.parse(expression, mode="eval")
    return visit(tree)


def build_builtin_tools(workspace: str | Path) -> List[Tool]:
    """Create a useful starter tool set bound to a workspace."""
    ws = Workspace(workspace)

    def calculate(expression: str) -> Dict[str, Any]:
        return {"expression": expression, "result": _safe_calculate(expression)}

    def read_text(path: str) -> str:
        file_path = ws.resolve(path)
        return file_path.read_text(encoding="utf-8")

    def read_text_range(path: str, start_line: int, end_line: int) -> Dict[str, Any]:
        """Read a 1-based inclusive line range from a UTF-8 file."""
        if start_line < 1:
            raise ValueError("start_line must be >= 1")
        if end_line < start_line:
            raise ValueError("end_line must be >= start_line")

        file_path = ws.resolve(path)
        lines = file_path.read_text(encoding="utf-8").splitlines()
        selected = lines[start_line - 1 : end_line]
        return {
            "path": str(file_path.relative_to(ws.root)),
            "start_line": start_line,
            "end_line": min(end_line, len(lines)),
            "total_lines": len(lines),
            "content": "\n".join(selected),
        }

    def write_text(path: str, content: str) -> Dict[str, Any]:
        file_path = ws.resolve(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {
            "written": str(file_path.relative_to(ws.root)),
            "characters": len(content),
            "lines": len(content.splitlines()),
        }

    def replace_text(path: str, old: str, new: str, expected_replacements: int = 1) -> Dict[str, Any]:
        """Replace text only when the exact expected match count is present."""
        if not old:
            raise ValueError("old must be non-empty")
        if expected_replacements < 1:
            raise ValueError("expected_replacements must be >= 1")

        file_path = ws.resolve(path)
        original = file_path.read_text(encoding="utf-8")
        actual = original.count(old)
        if actual != expected_replacements:
            raise ValueError(
                f"Replacement count mismatch for {path}: expected {expected_replacements}, found {actual}"
            )

        updated = original.replace(old, new)
        file_path.write_text(updated, encoding="utf-8")
        preview_index = max(updated.find(new), 0)
        preview = updated[preview_index : preview_index + 400]
        return {
            "path": str(file_path.relative_to(ws.root)),
            "replacements": actual,
            "characters_delta": len(updated) - len(original),
            "lines_before": len(original.splitlines()),
            "lines_after": len(updated.splitlines()),
            "preview": preview,
        }

    def append_text(path: str, content: str) -> Dict[str, Any]:
        """Append UTF-8 text to a workspace file, creating parents if needed."""
        file_path = ws.resolve(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with file_path.open("a", encoding="utf-8") as f:
            f.write(content)
        total = file_path.read_text(encoding="utf-8")
        return {
            "path": str(file_path.relative_to(ws.root)),
            "appended_characters": len(content),
            "total_characters": len(total),
            "total_lines": len(total.splitlines()),
        }

    def list_dir(path: str = ".") -> List[str]:
        dir_path = ws.resolve(path)
        if not dir_path.is_dir():
            raise NotADirectoryError(path)
        return sorted(str(p.relative_to(ws.root)) for p in dir_path.iterdir())

    def grep(pattern: str, path: str = ".") -> List[Dict[str, Any]]:
        """Simple substring search over .txt, .md, .py files in workspace."""
        root = ws.resolve(path)
        files = [root] if root.is_file() else list(root.rglob("*"))
        results: List[Dict[str, Any]] = []
        for file_path in files:
            if not file_path.is_file() or file_path.suffix not in {".txt", ".md", ".py", ".json", ".yaml", ".yml"}:
                continue
            try:
                lines = file_path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for lineno, line in enumerate(lines, start=1):
                if pattern.lower() in line.lower():
                    results.append({
                        "path": str(file_path.relative_to(ws.root)),
                        "line": lineno,
                        "text": line[:300],
                    })
                    if len(results) >= 50:
                        return results
        return results

    def _run_git(args: List[str]) -> Dict[str, Any]:
        try:
            completed = subprocess.run(
                ["git", "-C", str(ws.root), *args],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except FileNotFoundError:
            return {"ok": False, "error": "git executable was not found"}
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "git command timed out"}

        return {
            "ok": completed.returncode == 0,
            "returncode": completed.returncode,
            "stdout": completed.stdout[-8000:],
            "stderr": completed.stderr[-4000:],
        }

    def git_status() -> Dict[str, Any]:
        """Return concise git status for the workspace repository."""
        return _run_git(["status", "--short", "--branch"])

    def git_diff(path: str = ".") -> Dict[str, Any]:
        """Return git diff for a workspace path, or a graceful error outside git."""
        target = ws.resolve(path)
        relative = "." if target == ws.root else str(target.relative_to(ws.root))
        return _run_git(["diff", "--", relative])

    def run_shell(command: str, timeout_seconds: int = 20) -> Dict[str, Any]:
        """
        Run a shell command inside the workspace.

        This is marked dangerous and should normally require permission.
        For safety, we use shlex.split and shell=False.
        """
        args = shlex.split(command)
        if not args:
            raise ValueError("Empty command")
        completed = subprocess.run(
            args,
            cwd=ws.root,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        return {
            "returncode": completed.returncode,
            "stdout": completed.stdout[-4000:],
            "stderr": completed.stderr[-4000:],
        }

    return [
        Tool(
            name="calculate",
            description="Safely calculate a simple arithmetic expression. Use for math, cost, counts, or numeric checks.",
            parameters_schema={
                "type": "object",
                "properties": {"expression": {"type": "string", "description": "Arithmetic expression, e.g. (23*47)+5"}},
                "required": ["expression"],
                "additionalProperties": False,
            },
            function=calculate,
        ),
        Tool(
            name="read_text",
            description="Read a UTF-8 text file inside the workspace. Path must be relative to workspace.",
            parameters_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative file path inside workspace"}},
                "required": ["path"],
                "additionalProperties": False,
            },
            function=read_text,
        ),
        Tool(
            name="read_text_range",
            description="Read a 1-based inclusive line range from a UTF-8 file inside the workspace.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path inside workspace"},
                    "start_line": {"type": "integer", "description": "First line to read, 1-based"},
                    "end_line": {"type": "integer", "description": "Last line to read, inclusive"},
                },
                "required": ["path", "start_line", "end_line"],
                "additionalProperties": False,
            },
            function=read_text_range,
        ),
        Tool(
            name="write_text",
            description="Write UTF-8 text to a file inside the workspace. Mutates files and is traced.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path inside workspace"},
                    "content": {"type": "string", "description": "File content to write"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
            function=write_text,
        ),
        Tool(
            name="replace_text",
            description="Replace an exact text fragment in a workspace file only when the expected match count is found.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path inside workspace"},
                    "old": {"type": "string", "description": "Exact text to replace"},
                    "new": {"type": "string", "description": "Replacement text"},
                    "expected_replacements": {
                        "type": "integer",
                        "description": "Required number of replacements; defaults to 1",
                        "default": 1,
                    },
                },
                "required": ["path", "old", "new"],
                "additionalProperties": False,
            },
            function=replace_text,
        ),
        Tool(
            name="append_text",
            description="Append UTF-8 text to a file inside the workspace. Mutates files and is traced.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path inside workspace"},
                    "content": {"type": "string", "description": "Text to append"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
            function=append_text,
        ),
        Tool(
            name="list_dir",
            description="List files and directories inside a workspace folder.",
            parameters_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative directory path", "default": "."}},
                "required": [],
                "additionalProperties": False,
            },
            function=list_dir,
        ),
        Tool(
            name="grep",
            description="Search text files in the workspace for a substring pattern.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Substring pattern to search"},
                    "path": {"type": "string", "description": "Relative file or directory path", "default": "."},
                },
                "required": ["pattern"],
                "additionalProperties": False,
            },
            function=grep,
        ),
        Tool(
            name="git_status",
            description="Show concise git status for the workspace. Returns ok=false if git or a repository is unavailable.",
            parameters_schema={
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
            function=git_status,
        ),
        Tool(
            name="git_diff",
            description="Show git diff for a workspace path. Returns ok=false if git or a repository is unavailable.",
            parameters_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative path to diff", "default": "."}},
                "required": [],
                "additionalProperties": False,
            },
            function=git_diff,
        ),
        Tool(
            name="run_shell",
            description="Run a non-interactive shell command inside workspace. Dangerous: requires approval unless auto-approved.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Command to run, e.g. python -m pytest"},
                    "timeout_seconds": {"type": "integer", "description": "Timeout in seconds", "default": 20},
                },
                "required": ["command"],
                "additionalProperties": False,
            },
            function=run_shell,
            dangerous=True,
        ),
    ]
