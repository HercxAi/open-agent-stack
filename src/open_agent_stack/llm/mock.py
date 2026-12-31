"""Scripted chat client for tests and offline demos."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from open_agent_stack.models import ChatMessage, ChatResult, ToolSpec


class ScriptedClient:
    """Returns a queue of canned model responses, recording every request."""

    def __init__(
        self,
        responses: Sequence[ChatResult] | None = None,
        handler: Callable[[list[ChatMessage], list[ToolSpec] | None], ChatResult] | None = None,
    ) -> None:
        self.responses = list(responses or [])
        self.handler = handler
        self.calls: list[dict] = []

    async def complete(
        self,
        messages: list[ChatMessage],
        tools: list[ToolSpec] | None = None,
        model: str | None = None,
    ) -> ChatResult:
        self.calls.append(
            {
                "messages": [message.model_copy() for message in messages],
                "tools": [tool.name for tool in tools or []],
                "model": model,
            }
        )
        if self.handler is not None:
            return self.handler(messages, tools)
        if not self.responses:
            return ChatResult(content="(script exhausted)")
        return self.responses.pop(0)
