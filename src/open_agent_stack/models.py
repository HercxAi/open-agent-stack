"""Shared data models for messages, tools, and agent turns."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant", "tool"]


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):
    role: Role
    content: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)

    def to_openai(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"role": self.role}
        if self.content is not None:
            payload["content"] = self.content
        if self.name:
            payload["name"] = self.name
        if self.tool_call_id:
            payload["tool_call_id"] = self.tool_call_id
        if self.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": _dump_args(call.arguments),
                    },
                }
                for call in self.tool_calls
            ]
        return payload


class ChatResult(BaseModel):
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class ToolSpec(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any]
    risky: bool = False

    def to_openai(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class AgentProfile(BaseModel):
    name: str
    role: str = "specialist"
    description: str = ""
    persona: str = ""
    model: str | None = None
    tools: list[str] = Field(default_factory=list)


class TraceEvent(BaseModel):
    kind: str
    detail: dict[str, Any] = Field(default_factory=dict)


class AgentTurn(BaseModel):
    agent: str
    content: str
    messages: list[ChatMessage] = Field(default_factory=list)
    trace: list[TraceEvent] = Field(default_factory=list)
    pending_approvals: list[str] = Field(default_factory=list)


def _dump_args(arguments: dict[str, Any]) -> str:
    import json

    return json.dumps(arguments, ensure_ascii=False)
