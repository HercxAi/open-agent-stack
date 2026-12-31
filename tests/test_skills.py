from __future__ import annotations

from pathlib import Path

from open_agent_stack.skills.loader import SkillLibrary, parse_skill


def test_parse_skill_frontmatter(project_root: Path) -> None:
    skill = parse_skill(project_root / "skills" / "research.md")
    assert skill.name == "research"
    assert "Gather sources" in skill.description
    assert "primary sources" in skill.body.lower()


def test_library_lists_skills(project_root: Path) -> None:
    library = SkillLibrary(project_root / "skills")
    names = {skill.name for skill in library.list()}
    assert {"research", "write-clearly", "job-search"} <= names
    loaded = library.load("write-clearly")
    assert "Lead with the point" in loaded.body
