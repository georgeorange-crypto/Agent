"""Default skills for learning and demos."""
from __future__ import annotations

from pathlib import Path

from .skills import Skill, SkillRegistry


def build_default_skills(skill_dir: str | Path | None = None) -> SkillRegistry:
    """Return reusable skills, preferring file-based skills when present."""
    directory = Path(skill_dir) if skill_dir is not None else Path(__file__).resolve().parent.parent / "skills"
    if directory.exists():
        return SkillRegistry.from_directory(directory)
    return _fallback_default_skills()


def _fallback_default_skills() -> SkillRegistry:
    """Return hardcoded defaults when package data is unavailable."""
    return SkillRegistry(
        [
            Skill(
                name="Research Note",
                description="Read or synthesize material into a structured research note.",
                triggers=["paper", "论文", "research", "调研", "阅读", "总结"],
                priority=40,
                allowed_tools=["read_text", "read_text_range", "grep", "write_text"],
                instructions="""
When producing a research note, use this structure:
1. Problem: what question is being solved?
2. Method: what is the key mechanism?
3. Evidence: what source/tool result supports it?
4. Limitations: what is uncertain or missing?
5. Next action: what should the user do next?
Never invent citations or pretend to have read files that were not opened.
""",
            ),
            Skill(
                name="Coding Agent Loop",
                description="Safely inspect, modify, and test code in small steps.",
                triggers=["code", "代码", "bug", "修复", "test", "pytest", "仓库"],
                priority=50,
                allowed_tools=["list_dir", "grep", "read_text", "read_text_range", "replace_text", "git_diff"],
                risky_tools=["run_shell"],
                instructions="""
For coding tasks:
1. Inspect before editing: list files, grep, read relevant files.
2. Propose the smallest plausible change.
3. Edit only necessary files.
4. Run a targeted test or static check if available.
5. Report diff-level changes and remaining risks.
Avoid broad rewrites unless explicitly requested.
""",
            ),
            Skill(
                name="Lab Daily Report",
                description="Turn raw work logs into concise academic/engineering progress reports.",
                triggers=["日报", "周报", "工作汇报", "progress", "report"],
                priority=30,
                allowed_tools=["read_text", "grep", "write_text", "append_text"],
                instructions="""
For lab progress reports, organize output as:
- Today / This week: concrete work completed
- Evidence: files, experiments, commits, logs, or outputs
- Problems: blockers and hypotheses
- Next: 1-3 actionable next steps
- Risks: schedule, correctness, or dependency risks
Use concrete verbs and avoid empty slogans.
""",
            ),
            Skill(
                name="Agent Framework Development",
                description="Improve this educational Agent Harness in small, well-tested patches.",
                triggers=["agent harness", "framework", "mcp", "multi-agent", "eval", "trace"],
                priority=45,
                allowed_tools=["read_text", "read_text_range", "replace_text", "git_status", "git_diff"],
                risky_tools=["run_shell"],
                instructions="""
Keep the implementation readable and dependency-light. Prefer small public
interfaces, tests for each new behavior, and docs that match the code.
Never make dangerous shell execution auto-approved by default.
""",
            ),
        ]
    )
