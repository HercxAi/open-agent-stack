"""Load agent personas from YAML."""

from __future__ import annotations

from pathlib import Path

import yaml

from open_agent_stack.models import AgentProfile


def load_profiles(directory: Path) -> dict[str, AgentProfile]:
    profiles: dict[str, AgentProfile] = {}
    if not directory.exists():
        return profiles
    for path in sorted(directory.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        profile = AgentProfile.model_validate(data)
        profiles[profile.name] = profile
    return profiles
