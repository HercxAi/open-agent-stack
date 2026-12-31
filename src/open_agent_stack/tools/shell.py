"""Sandboxed shell execution with timeout and workspace cwd."""

from __future__ import annotations

import asyncio
from typing import Any

from open_agent_stack.models import ToolSpec
from open_agent_stack.safety.paths import WorkspaceJail
from open_agent_stack.tools.base import Tool

_BLOCKED = ("rm -rf /", "mkfs", ":(){", "dd if=", "shutdown", "reboot")


def shell_tool(jail: WorkspaceJail, timeout_seconds: int) -> Tool:
    async def run(args: dict[str, Any]) -> str:
        command = str(args.get("command") or "").strip()
        if not command:
            return "No command provided."
        lowered = command.lower()
        if any(token in lowered for token in _BLOCKED):
            return "Command blocked by safety policy."
        cwd = jail.resolve(str(args.get("cwd") or "."))
        proc = await asyncio.create_subprocess_shell(
            command,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        except TimeoutError:
            proc.kill()
            await proc.communicate()
            return f"Command timed out after {timeout_seconds}s."
        out = stdout.decode("utf-8", errors="replace")
        err = stderr.decode("utf-8", errors="replace")
        text = f"exit={proc.returncode}\n{out}"
        if err:
            text += f"\nstderr:\n{err}"
        return text[:20_000]

    return Tool(
        ToolSpec(
            name="shell",
            description="Run a shell command in the workspace. Requires approval.",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "cwd": {"type": "string"},
                },
                "required": ["command"],
            },
            risky=True,
        ),
        run,
    )
