"""Tool protocol."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from open_agent_stack.models import ToolSpec

ToolHandler = Callable[[dict[str, Any]], Awaitable[str]]


class Tool:
    def __init__(self, spec: ToolSpec, handler: ToolHandler) -> None:
        self.spec = spec
        self.handler = handler

    async def run(self, arguments: dict[str, Any]) -> str:
        return await self.handler(arguments)
