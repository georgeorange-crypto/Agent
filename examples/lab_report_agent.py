"""Offline lab-report use case for the Mini Agent Harness."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List


def collect_worklogs(root: str | Path, start_date: str, end_date: str) -> List[Dict[str, str]]:
    """Collect Markdown worklogs in the inclusive date range."""
    base = Path(root)
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end < start:
        raise ValueError("end_date must be >= start_date")

    records: List[Dict[str, str]] = []
    current = start
    while current <= end:
        path = base / "worklogs" / f"{current.isoformat()}.md"
        if path.exists():
            records.append({"date": current.isoformat(), "path": str(path), "content": path.read_text(encoding="utf-8")})
        current += timedelta(days=1)
    return records


def build_report(logs: List[Dict[str, str]], title: str) -> str:
    """Build a structured report from collected worklogs."""
    completed: List[str] = []
    blockers: List[str] = []
    next_actions: List[str] = []
    evidence: List[str] = []
    for log in logs:
        for line in log["content"].splitlines():
            stripped = line.strip(" -")
            lowered = stripped.lower()
            if not stripped or stripped.startswith("#"):
                continue
            if "block" in lowered or "问题" in stripped or "阻塞" in stripped:
                blockers.append(f"{log['date']}: {stripped}")
            elif "next" in lowered or "下一步" in stripped:
                next_actions.append(f"{log['date']}: {stripped}")
            elif "evidence" in lowered or "commit" in lowered or "file" in lowered or "证据" in stripped:
                evidence.append(f"{log['date']}: {stripped}")
            else:
                completed.append(f"{log['date']}: {stripped}")

    return "\n".join(
        [
            f"# {title}",
            "",
            "## Completed Work",
            _bullet_list(completed),
            "",
            "## Evidence",
            _bullet_list(evidence),
            "",
            "## Blockers",
            _bullet_list(blockers),
            "",
            "## Next Actions",
            _bullet_list(next_actions),
            "",
            "## Risks",
            "- Review source worklogs for missing evidence before formal submission.",
        ]
    )


def write_report(root: str | Path, relative_path: str, content: str) -> Path:
    """Write a report under the workspace root."""
    base = Path(root).resolve()
    target = (base / relative_path).resolve()
    if base not in target.parents and target != base:
        raise PermissionError(f"Path escapes workspace: {relative_path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def generate_simple_index(root: str | Path) -> Path:
    """Generate index.html with links to Markdown reports."""
    base = Path(root)
    report_paths = sorted((base / "reports").rglob("*.md")) if (base / "reports").exists() else []
    links = [f'<li><a href="{path.relative_to(base).as_posix()}">{path.stem}</a></li>' for path in report_paths]
    html = "<!doctype html>\n<title>Lab Reports</title>\n<h1>Lab Reports</h1>\n<ul>\n" + "\n".join(links) + "\n</ul>\n"
    target = base / "index.html"
    target.write_text(html, encoding="utf-8")
    return target


def main() -> None:
    """Create a sample weekly report from two worklogs."""
    root = Path("workspace_lab")
    (root / "worklogs").mkdir(parents=True, exist_ok=True)
    today = datetime.now().date()
    (root / "worklogs" / f"{today.isoformat()}.md").write_text(
        "- Implemented Agent Harness eval improvements\n- Evidence: tests/test_eval.py\n- Next: run final pytest\n",
        encoding="utf-8",
    )
    logs = collect_worklogs(root, today.isoformat(), today.isoformat())
    report = build_report(logs, f"Daily Summary {today.isoformat()}")
    write_report(root, f"reports/daily/{today.isoformat()}-summary.md", report)
    print(generate_simple_index(root))


def _bullet_list(items: List[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "- None recorded."


if __name__ == "__main__":
    main()
