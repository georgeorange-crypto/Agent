# Paper Reading Use Case

`examples/paper_reading_agent.py` starts with Markdown/TXT sources. It does not
parse PDFs.

Workspace convention:

```text
papers_md/*.md
notes/*.md
```

The note template includes problem, motivation, method, experiments/evidence,
limitations, relation to context compression or Agent Harness, and next
experiments.

The workflow refuses to invent citations. If the source file is missing, it
returns a missing-file note instead of generating claims.
