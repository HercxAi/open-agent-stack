"""Register tools and dispatch calls through the approval gate."""

from __future__ import annotations

from typing import Any

from open_agent_stack.models import ToolSpec
from open_agent_stack.safety.approvals import ApprovalGate
from open_agent_stack.safety.untrusted import wrap_untrusted
from open_agent_stack.tools.base import Tool


class ToolRegistry:
    def __init__(self, gate: ApprovalGate) -> None:
        self.gate = gate
        self._tools: dict[str, Tool] = {}

    def add(self, tool: Tool) -> None:
        self._tools[tool.spec.name] = tool

    def specs(self, names: list[str] | None = None) -> list[ToolSpec]:
        selected = names or list(self._tools)
        return [self._tools[name].spec for name in selected if name in self._tools]

    def names(self) -> list[str]:
        return list(self._tools)

    async def call(self, name: str, arguments: dict[str, Any]) -> str:
        if name not in self._tools:
            return wrap_untrusted(name, f"Unknown tool: {name}")
        allowed, reason = self.gate.check(name, arguments)
        if not allowed:
            return wrap_untrusted(name, reason or "Action blocked.")
        try:
            result = await self._tools[name].run(arguments)
        except Exception as exc:  # noqa: BLE001 — tool failures must return to the model
            result = f"Tool error: {exc}"
        return wrap_untrusted(name, result)


def build_registry(*_args: object, **_kwargs: object) -> ToolRegistry:
    raise NotImplementedError("Use open_agent_stack.runtime.factory.build_app")
