"""Offline paper-reading workflow for Markdown/TXT inputs."""
from __future__ import annotations

from pathlib import Path


SECTIONS = [
    "Problem",
    "Motivation",
    "Method",
    "Experiments/Evidence",
    "Limitations",
    "Relation to context compression / Agent Harness",
    "Next experiments",
]


def build_research_note_from_markdown(workspace: str | Path, paper_path: str) -> str:
    """Build a structured note from an available Markdown/TXT paper file."""
    root = Path(workspace).resolve()
    target = (root / paper_path).resolve()
    if root not in target.parents and target != root:
        raise PermissionError(f"Path escapes workspace: {paper_path}")
    if not target.exists():
        return f"# Research Note\n\nSource file missing: {paper_path}\n\nNo claims were generated."

    text = target.read_text(encoding="utf-8")
    summary = _compact_source(text)
    return "\n\n".join(
        [
            "# Research Note",
            f"Source: `{paper_path}`",
            f"## {SECTIONS[0]}\n{_find_line(text, ['problem', 'question', 'goal']) or summary}",
            f"## {SECTIONS[1]}\n{_find_line(text, ['motivation', 'why']) or 'Not explicitly stated in the source.'}",
            f"## {SECTIONS[2]}\n{_find_line(text, ['method', 'approach', 'algorithm']) or 'Not explicitly stated in the source.'}",
            f"## {SECTIONS[3]}\n{_find_line(text, ['experiment', 'evidence', 'result']) or 'Not explicitly stated in the source.'}",
            f"## {SECTIONS[4]}\n{_find_line(text, ['limitation', 'future work']) or 'Not explicitly stated in the source.'}",
            "## Relation to context compression / Agent Harness\n"
            "Use this note as grounded context; do not infer beyond the source text.",
            "## Next experiments\n- Compare this note against the original source before citing it.",
        ]
    )


def write_note(workspace: str | Path, note_path: str, content: str) -> Path:
    """Write a generated note inside the workspace."""
    root = Path(workspace).resolve()
    target = (root / note_path).resolve()
    if root not in target.parents and target != root:
        raise PermissionError(f"Path escapes workspace: {note_path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def main() -> None:
    """Create a sample paper note."""
    root = Path("workspace_papers")
    (root / "papers_md").mkdir(parents=True, exist_ok=True)
    (root / "papers_md" / "sample.md").write_text(
        "# Sample\nProblem: Agents lose useful state.\nMethod: summarize state.\nExperiment: inspect traces.\n",
        encoding="utf-8",
    )
    note = build_research_note_from_markdown(root, "papers_md/sample.md")
    print(write_note(root, "notes/sample-note.md", note))


def _find_line(text: str, keywords: list[str]) -> str:
    for line in text.splitlines():
        lowered = line.lower()
        if any(keyword in lowered for keyword in keywords):
            return line.strip("# -")
    return ""


def _compact_source(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip("# -")
        if stripped:
            return stripped[:300]
    return "The source file is empty."


if __name__ == "__main__":
    main()
