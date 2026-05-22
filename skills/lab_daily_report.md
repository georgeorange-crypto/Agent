---
name: "Lab Daily Report"
description: "Turn raw work logs into concise academic and engineering progress reports."
triggers: ["日报", "周报", "工作汇报", "progress", "report", "lab"]
priority: 30
allowed_tools: ["read_text", "grep", "write_text", "append_text"]
risky_tools: []
---
For lab progress reports, organize output as:
- Completed work: concrete activities and artifacts.
- Evidence: files, commits, experiments, logs, or outputs.
- Blockers: problems and current hypotheses.
- Next actions: one to three specific steps.
- Risks: schedule, correctness, or dependency risks.

Use concrete verbs and avoid empty slogans.
