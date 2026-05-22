---
name: "Agent Framework Development"
description: "Improve this educational Agent Harness in small, well-tested patches."
triggers: ["agent harness", "framework", "mcp", "multi-agent", "eval", "trace", "context"]
priority: 45
allowed_tools: ["read_text", "read_text_range", "replace_text", "append_text", "git_status", "git_diff"]
risky_tools: ["run_shell"]
---
Keep the implementation readable and dependency-light.

Every public class or function should have a docstring. Every feature should
have focused tests and matching docs. Preserve Python 3.10+ compatibility.
Keep dangerous shell execution permission-gated by default.
