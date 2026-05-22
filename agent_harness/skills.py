"""Skill abstraction.

A Skill is not a tool. A tool is an executable action. A skill is a reusable
procedure, instruction pack, template, or domain-specific method that teaches
an agent how to approach a class of tasks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import json
from typing import Iterable, List


@dataclass
class Skill:
    """Reusable task method loaded into the system prompt when relevant."""

    name: str
    description: str
    instructions: str
    triggers: List[str] = field(default_factory=list)
    priority: int = 0
    allowed_tools: List[str] = field(default_factory=list)
    risky_tools: List[str] = field(default_factory=list)

    def matches(self, text: str) -> bool:
        lowered = text.lower()
        return any(trigger.lower() in lowered for trigger in self.triggers)

    def render(self) -> str:
        parts = [
            f"### Skill: {self.name}",
            f"Description: {self.description}",
        ]
        if self.allowed_tools:
            parts.append("Allowed tools (advisory): " + ", ".join(self.allowed_tools))
        if self.risky_tools:
            parts.append("Risky tools (use sparingly): " + ", ".join(self.risky_tools))
        parts.append("Instructions:\n" + self.instructions.strip())
        return "\n".join(parts)


class SkillRegistry:
    """Selects skills based on simple keyword triggers."""

    def __init__(self, skills: Iterable[Skill] | None = None):
        self.skills = list(skills or [])

    def add(self, skill: Skill) -> None:
        self.skills.append(skill)

    @classmethod
    def from_directory(cls, path: str | Path) -> "SkillRegistry":
        """Load skills from Markdown or JSON files in a directory."""
        root = Path(path)
        if not root.exists():
            raise FileNotFoundError(f"Skill directory does not exist: {root}")
        if not root.is_dir():
            raise NotADirectoryError(f"Skill path is not a directory: {root}")

        files: List[Path] = []
        for child in sorted(root.iterdir()):
            if child.is_dir():
                for candidate in ("SKILL.md", "skill.md", "skill.json"):
                    skill_file = child / candidate
                    if skill_file.exists():
                        files.append(skill_file)
                        break
            elif child.suffix.lower() in {".md", ".json"}:
                files.append(child)

        registry = cls()
        for file_path in files:
            registry.add(_load_skill_file(file_path))
        return registry

    def select(self, user_task: str, limit: int = 3) -> List[Skill]:
        selected = [skill for skill in self.skills if skill.matches(user_task)]
        selected.sort(key=lambda skill: skill.priority, reverse=True)
        return selected[:limit]

    def render_selected(self, user_task: str) -> str:
        selected = self.select(user_task)
        if not selected:
            return ""
        return "\n\n".join(skill.render() for skill in selected)


def _load_skill_file(path: Path) -> Skill:
    try:
        if path.suffix.lower() == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            instructions = str(data.pop("instructions", ""))
            return _skill_from_metadata(data, instructions, path)

        text = path.read_text(encoding="utf-8")
        metadata, instructions = _split_frontmatter(text)
        return _skill_from_metadata(metadata, instructions, path)
    except Exception as exc:  # noqa: BLE001 - give callers a clear file path
        raise ValueError(f"Malformed skill file {path}: {exc}") from exc


def _split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        raise ValueError("Markdown skill files must start with frontmatter delimited by ---")
    lines = text.splitlines()
    end_index = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end_index = index
            break
    if end_index is None:
        raise ValueError("frontmatter closing --- not found")
    metadata = _parse_simple_frontmatter(lines[1:end_index])
    instructions = "\n".join(lines[end_index + 1 :]).strip()
    return metadata, instructions


def _parse_simple_frontmatter(lines: List[str]) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"invalid metadata line: {raw_line}")
        key, value = line.split(":", 1)
        metadata[key.strip()] = _parse_metadata_value(value.strip())
    return metadata


def _parse_metadata_value(value: str) -> Any:
    if not value:
        return ""
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        pass
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        return [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
    return value.strip("\"'")


def _as_list(value: Any) -> List[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    raise TypeError(f"expected list or string, got {type(value).__name__}")


def _skill_from_metadata(metadata: dict[str, Any], instructions: str, path: Path) -> Skill:
    name = str(metadata.get("name") or "").strip()
    description = str(metadata.get("description") or "").strip()
    if not name:
        raise ValueError("missing required metadata field: name")
    if not description:
        raise ValueError("missing required metadata field: description")
    if not instructions:
        raise ValueError("instructions body is empty")

    priority_value = metadata.get("priority", 0)
    try:
        priority = int(priority_value)
    except (TypeError, ValueError) as exc:
        raise ValueError("priority must be an integer") from exc

    return Skill(
        name=name,
        description=description,
        instructions=instructions,
        triggers=_as_list(metadata.get("triggers", [])),
        priority=priority,
        allowed_tools=_as_list(metadata.get("allowed_tools", [])),
        risky_tools=_as_list(metadata.get("risky_tools", [])),
    )
