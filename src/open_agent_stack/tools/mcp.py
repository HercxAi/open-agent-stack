"""Minimal MCP stdio client: initialize, list tools, call tools."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from open_agent_stack.config import MCPServerConfig
from open_agent_stack.models import ToolSpec
from open_agent_stack.tools.base import Tool


class MCPStdioClient:
    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self._proc: asyncio.subprocess.Process | None = None
        self._next_id = 1
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        if self._proc is not None:
            return
        env = None
        if self.config.env:
            import os

            env = {**os.environ, **self.config.env}
        self._proc = await asyncio.create_subprocess_exec(
            self.config.command,
            *self.config.args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        await self.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "open-agent-stack", "version": "0.1.0"},
            },
        )
        await self.notify("notifications/initialized")

    async def close(self) -> None:
        if self._proc is None:
            return
        if self._proc.stdin:
            self._proc.stdin.close()
        self._proc.terminate()
        try:
            await asyncio.wait_for(self._proc.wait(), timeout=3)
        except TimeoutError:
            self._proc.kill()
        self._proc = None

    async def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        await self._write({"jsonrpc": "2.0", "method": method, "params": params or {}})

    async def request(self, method: str, params: dict[str, Any] | None = None) -> Any:
        async with self._lock:
            request_id = self._next_id
            self._next_id += 1
            await self._write(
                {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}
            )
            while True:
                message = await self._read()
                if message.get("id") == request_id:
                    if "error" in message:
                        raise RuntimeError(message["error"])
                    return message.get("result")

    async def list_tools(self) -> list[dict[str, Any]]:
        await self.start()
        result = await self.request("tools/list")
        return list((result or {}).get("tools") or [])

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        await self.start()
        result = await self.request("tools/call", {"name": name, "arguments": arguments})
        content = (result or {}).get("content") or []
        texts = [item.get("text", "") for item in content if isinstance(item, dict)]
        return "\n".join(texts) or json.dumps(result)

    async def _write(self, payload: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise RuntimeError("MCP server is not running.")
        line = json.dumps(payload, ensure_ascii=False) + "\n"
        self._proc.stdin.write(line.encode("utf-8"))
        await self._proc.stdin.drain()

    async def _read(self) -> dict[str, Any]:
        if self._proc is None or self._proc.stdout is None:
            raise RuntimeError("MCP server is not running.")
        while True:
            raw = await asyncio.wait_for(self._proc.stdout.readline(), timeout=20)
            if not raw:
                raise RuntimeError("MCP server closed stdout.")
            line = raw.decode("utf-8").strip()
            if not line:
                continue
            return json.loads(line)


class MCPHub:
    def __init__(self, servers: list[MCPServerConfig]) -> None:
        self.clients = {server.name: MCPStdioClient(server) for server in servers}

    async def close(self) -> None:
        for client in self.clients.values():
            await client.close()

    async def list_all(self) -> str:
        if not self.clients:
            return "No MCP servers configured."
        lines: list[str] = []
        for name, client in self.clients.items():
            try:
                tools = await client.list_tools()
            except Exception as exc:  # noqa: BLE001
                lines.append(f"{name}: error ({exc})")
                continue
            lines.append(f"{name}:")
            for tool in tools:
                lines.append(f"  - {tool.get('name')}: {tool.get('description', '')}")
        return "\n".join(lines)

    async def call(self, server: str, tool: str, arguments: dict[str, Any]) -> str:
        if server not in self.clients:
            known = ", ".join(self.clients) or "(none)"
            return f"Unknown MCP server '{server}'. Known: {known}"
        return await self.clients[server].call_tool(tool, arguments)


def mcp_tools(hub: MCPHub) -> list[Tool]:
    async def mcp_list(_args: dict[str, Any]) -> str:
        return await hub.list_all()

    async def mcp_call(args: dict[str, Any]) -> str:
        server = str(args.get("server") or "")
        tool = str(args.get("tool") or "")
        arguments = args.get("arguments") or {}
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if not isinstance(arguments, dict):
            arguments = {}
        return await hub.call(server, tool, arguments)

    return [
        Tool(
            ToolSpec(
                name="mcp_list",
                description="List tools exposed by configured MCP servers.",
                parameters={"type": "object", "properties": {}},
            ),
            mcp_list,
        ),
        Tool(
            ToolSpec(
                name="mcp_call",
                description="Call a tool on a configured MCP server. Requires approval.",
                parameters={
                    "type": "object",
                    "properties": {
                        "server": {"type": "string"},
                        "tool": {"type": "string"},
                        "arguments": {"type": "object"},
                    },
                    "required": ["server", "tool"],
                },
                risky=True,
            ),
            mcp_call,
        ),
    ]
