from __future__ import annotations

import sys
from pathlib import Path

import pytest

from open_agent_stack.config import MCPServerConfig
from open_agent_stack.tools.mcp import MCPHub


@pytest.mark.asyncio
async def test_mcp_stdio_echo(project_root: Path) -> None:
    server = MCPServerConfig(
        name="echo",
        command=sys.executable,
        args=[str(project_root / "tests" / "fixtures" / "mcp_echo_server.py")],
    )
    hub = MCPHub([server])
    try:
        listing = await hub.list_all()
        assert "echo" in listing
        result = await hub.call("echo", "echo", {"text": "ping"})
        assert result == "echo:ping"
    finally:
        await hub.close()
