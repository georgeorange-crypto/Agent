# Lab Report Use Case

`examples/lab_report_agent.py` turns daily Markdown worklogs into structured
reports and an `index.html`.

Workspace convention:

```text
worklogs/YYYY-MM-DD.md
reports/daily/YYYY-MM-DD-summary.md
reports/weekly/YYYY-WW-summary.md
index.html
```

Reports include completed work, evidence, blockers, next actions, and risks.
This supports research or internship traceability by keeping work evidence close
to the generated summary.
