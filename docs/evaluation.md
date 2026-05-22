# Evaluation

`agent_harness.eval_runner` runs JSONL tasks in isolated workspaces and writes
results to `runs/eval_results.jsonl`.

Supported task fields:

- `id`
- `input`
- `workspace_setup`
- `expected_files`
- `must_contain`
- `forbidden_contains`
- `max_steps`
- `allowed_tools`
- `expected_tool_calls`

Example:

```json
{"id":"write","input":"write done to out.txt","expected_files":["out.txt"],"expected_tool_calls":["write_text"],"must_contain":["done"]}
```

The summary reports pass rate, average steps, tool calls per task, and failed
task ids. Use `python -m agent_harness.trace_analyzer <trace.jsonl>` for per-run
diagnostics.
