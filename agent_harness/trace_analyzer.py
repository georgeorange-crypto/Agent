"""Trace analysis utilities for Agent Harness JSONL traces."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Dict, List
import json
import sys


def load_trace(path: str | Path) -> List[Dict[str, Any]]:
    """Load a JSONL trace file."""
    events: List[Dict[str, Any]] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            events.append(json.loads(line))
    return events


def analyze_trace(path: str | Path) -> Dict[str, Any]:
    """Summarize model calls, tool calls, failures, and final status."""
    events = load_trace(path)
    event_counts = Counter(event.get("type") for event in events)
    tool_calls = [
        event.get("data", {}).get("name")
        for event in events
        if event.get("type") == "tool_call_start"
    ]
    failures = []
    for event in events:
        if event.get("type") != "tool_call_end":
            continue
        result_text = str(event.get("data", {}).get("result", ""))
        if '"ok": false' in result_text.lower():
            failures.append(event.get("data", {}).get("call_id"))

    final_events = [event for event in events if event.get("type") == "run_end"]
    final_data = final_events[-1].get("data", {}) if final_events else {}
    return {
        "path": str(path),
        "events": len(events),
        "event_counts": dict(event_counts),
        "model_calls": event_counts.get("model_request", 0),
        "tool_calls": tool_calls,
        "tool_call_count": len(tool_calls),
        "tool_failures": failures,
        "final_status": final_data.get("status"),
        "steps": final_data.get("steps"),
    }


def main() -> None:
    """CLI entrypoint."""
    if len(sys.argv) < 2:
        print("Usage: python -m agent_harness.trace_analyzer runs/trace.jsonl")
        raise SystemExit(2)
    print(json.dumps(analyze_trace(sys.argv[1]), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
