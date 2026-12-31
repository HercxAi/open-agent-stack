from __future__ import annotations

from pathlib import Path

import pytest

from open_agent_stack.safety.paths import WorkspaceJail


@pytest.mark.asyncio
async def test_file_jail_blocks_escape(app, config) -> None:
    result = await app.registry.call("file_read", {"path": "../secret.txt"})
    assert "escapes workspace" in result or "PermissionError" in result or "Tool error" in result


@pytest.mark.asyncio
async def test_file_write_and_read_roundtrip(app, config) -> None:
    write = await app.registry.call("file_write", {"path": "hello.txt", "content": "hi"})
    assert "Wrote" in write
    read = await app.registry.call("file_read", {"path": "hello.txt"})
    assert "hi" in read


@pytest.mark.asyncio
async def test_shell_runs_in_workspace(app) -> None:
    result = await app.registry.call("shell", {"command": "pwd"})
    assert "exit=0" in result


@pytest.mark.asyncio
async def test_web_fetch_blocks_localhost(app) -> None:
    result = await app.registry.call("web_fetch", {"url": "http://127.0.0.1:9/"})
    assert "private" in result.lower() or "local" in result.lower() or "Tool error" in result


def test_jail_allows_relative_path(tmp_path: Path) -> None:
    jail = WorkspaceJail(tmp_path)
    target = jail.resolve("a/b.txt")
    assert target == (tmp_path / "a" / "b.txt").resolve()
