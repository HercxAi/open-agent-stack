from __future__ import annotations

from open_agent_stack.runtime.profiles import load_profiles


def test_default_team(project_root) -> None:
    profiles = load_profiles(project_root / "config" / "agents")
    assert profiles["coordinator"].role == "primary"
    assert "delegate" in profiles["coordinator"].tools
    assert "researcher" in profiles
    assert "writer" in profiles


def test_job_search_team(project_root) -> None:
    profiles = load_profiles(project_root / "config" / "agents" / "job-search")
    assert set(profiles) == {"job-coordinator", "listings", "resume", "outreach"}
