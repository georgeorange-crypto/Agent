"""JSONL trace writer."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from .schema import TraceEvent


class TraceLogger:
    """
    Append-only JSONL trace logger.

    Each line is a self-contained JSON object. This makes it easy to inspect
    traces with shell tools, Python, pandas, or future dashboards.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event_type: str, **data: Any) -> None:
        event = TraceEvent(type=event_type, data=data)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(event.to_json_text() + "\n")

    def reset(self) -> None:
        if self.path.exists():
            self.path.unlink()
