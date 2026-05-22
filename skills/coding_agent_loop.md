---
name: "Coding Agent Loop"
description: "Safely inspect, modify, and test code in small steps."
triggers: ["code", "代码", "bug", "修复", "test", "pytest", "仓库"]
priority: 50
allowed_tools: ["list_dir", "grep", "read_text", "read_text_range", "replace_text", "append_text", "git_status", "git_diff"]
risky_tools: ["run_shell"]
---
For coding tasks:
1. Inspect before editing: list files, search, and read the relevant range.
2. Make the smallest plausible change.
3. Prefer deterministic patch-style edits over whole-file rewrites.
4. Run focused tests or checks when available.
5. Report changed behavior, validation, and remaining risks.

Avoid broad rewrites unless explicitly requested.
