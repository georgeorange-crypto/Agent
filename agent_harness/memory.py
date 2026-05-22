"""Simple memory components."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List
import json


@dataclass
class ShortTermMemory:
    """
    Recent conversation memory kept in-process.

    This is not vector memory. It is a lightweight buffer that helps the Agent
    remember recent turns while the main messages list may be compressed later.
    """

    max_items: int = 10
    items: List[str] = field(default_factory=list)

    def add(self, text: str) -> None:
        self.items.append(text)
        if len(self.items) > self.max_items:
            self.items = self.items[-self.max_items :]

    def render(self) -> str:
        if not self.items:
            return ""
        return "\n".join(f"- {item}" for item in self.items)


class JsonlLongTermMemory:
    """
    Very small persistent memory store.

    It uses JSONL and substring search so that the framework has zero embedding
    dependency. Later, you can replace this class with vector retrieval.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, text: str, tag: str = "note") -> None:
        record = {"tag": tag, "text": text}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def search(self, query: str, limit: int = 5) -> List[str]:
        if not self.path.exists():
            return []
        query_terms = [t.lower() for t in query.split() if t.strip()]
        results: List[str] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = str(record.get("text", ""))
            haystack = text.lower()
            if not query_terms or any(term in haystack for term in query_terms):
                results.append(text)
            if len(results) >= limit:
                break
        return results
