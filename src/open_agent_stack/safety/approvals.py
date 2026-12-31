"""Approval gates for risky tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from open_agent_stack.memory.store import MemoryStore

PromptFn = Callable[[str, dict[str, Any]], bool]


class ApprovalGate:
    def __init__(
        self,
        mode: str,
        risky_tools: list[str],
        store: MemoryStore | None = None,
        prompt: PromptFn | None = None,
    ) -> None:
        self.mode = mode
        self.risky_tools = set(risky_tools)
        self.store = store
        self.prompt = prompt
        self.pending: list[str] = []

    def is_risky(self, tool: str) -> bool:
        return tool in self.risky_tools

    def check(self, tool: str, arguments: dict[str, Any]) -> tuple[bool, str | None]:
        if not self.is_risky(tool):
            return True, None
        if self.mode == "auto":
            return True, None
        if self.mode == "deny":
            return False, f"Denied by policy: {tool} requires approval."
        if self.mode == "prompt":
            allowed = bool(self.prompt and self.prompt(tool, arguments))
            if allowed:
                return True, None
            return False, f"User declined {tool}."
        if self.mode == "queue":
            if self.store is None:
                return False, "Approval queue is not available."
            approval_id = self.store.create_approval(tool, arguments)
            self.pending.append(approval_id)
            return False, (
                f"Approval required for {tool}. Pending id: {approval_id}. "
                "Ask the user to approve it, then retry."
            )
        return False, f"Unknown approval mode: {self.mode}"
