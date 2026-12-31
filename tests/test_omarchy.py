from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

from open_agent_stack.runtime.profiles import load_profiles


def test_omarchy_agent_profile(project_root: Path) -> None:
    profiles = load_profiles(project_root / "integrations" / "omarchy" / "agents")
    agent = profiles["omarchy-automator"]
    assert "powershell" in agent.tools
    assert agent.role == "primary"


def test_omarchy_scripts_exist(project_root: Path) -> None:
    scripts = project_root / "integrations" / "omarchy" / "scripts"
    names = {path.name for path in scripts.glob("*.ps1")}
    assert {
        "health-report.ps1",
        "clean-caches.ps1",
        "backup-dotfiles.ps1",
        "backup-hyprland.ps1",
    } <= names


def test_install_script_dry_run(project_root: Path) -> None:
    script = project_root / "integrations" / "omarchy" / "install.sh"
    assert script.exists()
    mode = script.stat().st_mode
    assert mode & stat.S_IXUSR
    result = subprocess.run(
        ["bash", str(script), "--dry-run", "--skip-packages"],
        check=True,
        capture_output=True,
        text=True,
        cwd=project_root,
        env={**os.environ, "HOME": str(project_root / "tests")},
    )
    assert "dry-run" in result.stdout.lower()
    assert "powershell" in result.stdout.lower() or "pwsh" in result.stdout.lower()
