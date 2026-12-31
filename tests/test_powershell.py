from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from open_agent_stack.llm.mock import ScriptedClient
from open_agent_stack.runtime.factory import build_app
from open_agent_stack.safety.paths import WorkspaceJail
from open_agent_stack.tools.powershell import powershell_tool


def _tool_json(raw: str) -> dict:
    start = raw.index("{")
    end = raw.rindex("}") + 1
    return json.loads(raw[start:end])


def _install_mock(tmp_path: Path) -> Path:
    source = Path(__file__).parent / "fixtures" / "mock_pwsh.py"
    target = tmp_path / "pwsh"
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    target.chmod(target.stat().st_mode | stat.S_IEXEC)
    return target


@pytest.mark.asyncio
async def test_powershell_command_returns_structured_json(config, tmp_path: Path) -> None:
    mock = _install_mock(tmp_path)
    log = tmp_path / "pwsh-log.json"
    os.environ["OAS_MOCK_PWSH_LOG"] = str(log)
    config.safety.powershell_executable = str(mock)
    app = build_app(config, client=ScriptedClient())
    try:
        raw = await app.registry.call(
            "powershell",
            {"command": "Get-Date", "cwd": ".", "json": True},
        )
        payload = _tool_json(raw)
        assert payload["ok"] is True
        assert payload["json"]["mock"] is True
        assert "ConvertTo-Json" in payload["json"]["command"]
        logged = json.loads(log.read_text(encoding="utf-8"))
        assert "-NoProfile" in logged["argv"]
        assert "-NonInteractive" in logged["argv"]
        assert "-Command" in logged["argv"]
    finally:
        os.environ.pop("OAS_MOCK_PWSH_LOG", None)
        await app.aclose()


@pytest.mark.asyncio
async def test_powershell_script_and_cwd(config, tmp_path: Path) -> None:
    mock = _install_mock(tmp_path)
    config.safety.powershell_executable = str(mock)
    workspace = Path(config.runtime.workspace)
    script = workspace / "health.ps1"
    script.write_text("Get-Date | ConvertTo-Json\n", encoding="utf-8")
    nested = workspace / "reports"
    nested.mkdir()
    app = build_app(config, client=ScriptedClient())
    try:
        raw = await app.registry.call(
            "powershell",
            {"script": "health.ps1", "arguments": ["-Brief"], "cwd": "reports"},
        )
        assert "health.ps1" in raw
        assert "-Brief" in raw
        assert str(nested.resolve()) in raw
    finally:
        await app.aclose()


@pytest.mark.asyncio
async def test_powershell_timeout(tmp_path: Path) -> None:
    mock = _install_mock(tmp_path)
    jail = WorkspaceJail(tmp_path)
    tool = powershell_tool(jail, timeout_seconds=1, executable=str(mock))
    result = json.loads(await tool.run({"command": "Start-Sleep -Seconds 5", "json": False, "timeout_seconds": 1}))
    assert result["timed_out"] is True
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_powershell_blocks_destructive_command(tmp_path: Path) -> None:
    mock = _install_mock(tmp_path)
    jail = WorkspaceJail(tmp_path)
    tool = powershell_tool(jail, timeout_seconds=5, executable=str(mock))
    result = json.loads(await tool.run({"command": "Stop-Computer"}))
    assert result["ok"] is False
    assert "blocked" in result["error"].lower()


@pytest.mark.asyncio
async def test_powershell_respects_deny_approval(config, tmp_path: Path) -> None:
    mock = _install_mock(tmp_path)
    config.safety.powershell_executable = str(mock)
    config.safety.approval_mode = "deny"
    app = build_app(config, client=ScriptedClient())
    try:
        result = await app.registry.call("powershell", {"command": "Get-Date"})
        assert "Denied" in result or "approval" in result.lower()
    finally:
        await app.aclose()


@pytest.mark.asyncio
async def test_powershell_jail_blocks_escape(config, tmp_path: Path) -> None:
    mock = _install_mock(tmp_path)
    config.safety.powershell_executable = str(mock)
    app = build_app(config, client=ScriptedClient())
    try:
        result = await app.registry.call("powershell", {"command": "Get-Date", "cwd": "/etc"})
        assert "escapes workspace" in result or "Tool error" in result
    finally:
        await app.aclose()


@pytest.mark.asyncio
async def test_real_pwsh_if_installed(config) -> None:
    import shutil

    if shutil.which("pwsh") is None:
        pytest.skip("pwsh is not installed")
    app = build_app(config, client=ScriptedClient())
    try:
        raw = await app.registry.call(
            "powershell",
            {"command": "[pscustomobject]@{ status = 'ok'; host = $PSVersionTable.PSVersion.ToString() }"},
        )
        assert '"ok": true' in raw or '"ok":true' in raw
        assert "status" in raw
    finally:
        await app.aclose()
