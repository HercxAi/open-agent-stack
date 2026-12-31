"""Load markdown skills with YAML frontmatter."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Skill:
    name: str
    description: str
    body: str
    path: Path


class SkillLibrary:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._skills: dict[str, Skill] = {}
        self.reload()

    def reload(self) -> None:
        self._skills = {}
        if not self.directory.exists():
            return
        for path in sorted(self.directory.glob("*.md")):
            skill = parse_skill(path)
            self._skills[skill.name] = skill

    def list(self) -> list[Skill]:
        return list(self._skills.values())

    def catalog(self) -> str:
        if not self._skills:
            return "No skills are installed."
        lines = ["Available skills (load one with skill_load before using it):"]
        for skill in self._skills.values():
            lines.append(f"- {skill.name}: {skill.description}")
        return "\n".join(lines)

    def load(self, name: str) -> Skill:
        if name not in self._skills:
            known = ", ".join(self._skills) or "(none)"
            raise KeyError(f"Unknown skill '{name}'. Known: {known}")
        return self._skills[name]


def parse_skill(path: Path) -> Skill:
    text = path.read_text(encoding="utf-8")
    name = path.stem
    description = ""
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            meta = yaml.safe_load(parts[1]) or {}
            name = str(meta.get("name") or name)
            description = str(meta.get("description") or "")
            body = parts[2].strip()
    return Skill(name=name, description=description, body=body, path=path)
