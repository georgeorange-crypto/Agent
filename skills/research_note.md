---
name: "Research Note"
description: "Read or synthesize material into a structured research note."
triggers: ["paper", "论文", "research", "调研", "阅读", "总结"]
priority: 40
allowed_tools: ["read_text", "read_text_range", "grep", "write_text"]
risky_tools: []
---
When producing a research note, use this structure:
1. Problem: what question is being solved?
2. Motivation: why it matters.
3. Method: the key mechanism.
4. Experiments/Evidence: what source or tool result supports it.
5. Limitations: what is uncertain or missing.
6. Relation to Agent Harness or context engineering when relevant.
7. Next experiments: concrete follow-up actions.

Never invent citations or pretend to have read unavailable content.
