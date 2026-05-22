# Skills

A Tool is an executable action. A Skill is a reusable task method that becomes
part of the agent's instructions when its triggers match the user task.

Default skills live in `skills/*.md`. Each file uses simple frontmatter:

```markdown
---
name: "Coding Agent Loop"
description: "Safely inspect, modify, and test code in small steps."
triggers: ["code", "bug", "pytest"]
priority: 50
allowed_tools: ["read_text", "replace_text", "git_diff"]
risky_tools: ["run_shell"]
---
Instructions for the agent.
```

`allowed_tools` and `risky_tools` are advisory instructions today. Permission
enforcement still happens in `PermissionPolicy`.

Malformed skill files raise a `ValueError` that includes the file path so broken
skill packs are easy to debug.
