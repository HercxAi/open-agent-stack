"""OpenAI-compatible chat client for Ollama, vLLM, and llama.cpp."""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

import httpx

from open_agent_stack.config import LLMConfig
from open_agent_stack.models import ChatMessage, ChatResult, ToolCall, ToolSpec


class ChatClient(Protocol):
    async def complete(
        self,
        messages: list[ChatMessage],
        tools: list[ToolSpec] | None = None,
        model: str | None = None,
    ) -> ChatResult: ...


class OpenAICompatClient:
    """Minimal chat-completions client. Works with any compatible local server."""

    def __init__(self, config: LLMConfig, http: httpx.AsyncClient | None = None) -> None:
        self.config = config
        self._http = http
        self._owns_http = http is None

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self.config.timeout_seconds)
        return self._http

    async def aclose(self) -> None:
        if self._owns_http and self._http is not None:
            await self._http.aclose()
            self._http = None

    async def complete(
        self,
        messages: list[ChatMessage],
        tools: list[ToolSpec] | None = None,
        model: str | None = None,
    ) -> ChatResult:
        payload: dict[str, Any] = {
            "model": model or self.config.model,
            "messages": [message.to_openai() for message in messages],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        if tools:
            payload["tools"] = [tool.to_openai() for tool in tools]

        client = await self._client()
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {self.config.api_key}"}
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return parse_chat_completion(data)

    async def embed(self, texts: list[str], model: str) -> list[list[float]]:
        client = await self._client()
        url = self.config.base_url.rstrip("/") + "/embeddings"
        headers = {"Authorization": f"Bearer {self.config.api_key}"}
        response = await client.post(
            url, json={"model": model, "input": texts}, headers=headers
        )
        response.raise_for_status()
        data = response.json()
        items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
        return [item["embedding"] for item in items]

    async def ping(self) -> dict[str, Any]:
        client = await self._client()
        url = self.config.base_url.rstrip("/") + "/models"
        headers = {"Authorization": f"Bearer {self.config.api_key}"}
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return response.json()


def parse_chat_completion(data: dict[str, Any]) -> ChatResult:
    choices = data.get("choices") or []
    if not choices:
        return ChatResult(content="", raw=data)
    message = choices[0].get("message") or {}
    content = message.get("content")
    tool_calls = [_parse_tool_call(item, index) for index, item in enumerate(message.get("tool_calls") or [])]
    if not tool_calls and isinstance(content, str):
        recovered = recover_tool_calls_from_text(content)
        if recovered:
            return ChatResult(content=None, tool_calls=recovered, raw=data)
    return ChatResult(content=content, tool_calls=tool_calls, raw=data)


def _parse_tool_call(item: dict[str, Any], index: int) -> ToolCall:
    function = item.get("function") or item
    raw_args = function.get("arguments", {})
    if isinstance(raw_args, str):
        try:
            arguments = json.loads(raw_args) if raw_args.strip() else {}
        except json.JSONDecodeError:
            arguments = {"_raw": raw_args}
    elif isinstance(raw_args, dict):
        arguments = raw_args
    else:
        arguments = {}
    return ToolCall(
        id=str(item.get("id") or f"call_{index}"),
        name=str(function.get("name") or ""),
        arguments=arguments,
    )


_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


def recover_tool_calls_from_text(content: str) -> list[ToolCall]:
    """Recover tool calls when a local model prints JSON instead of using the tools field."""
    text = content.strip()
    candidates = [text]
    fenced = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidates.extend(fenced)
    match = _JSON_BLOCK.search(text)
    if match:
        candidates.append(match.group(0))

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        calls = _tool_calls_from_obj(parsed)
        if calls:
            return calls
    return []


def _tool_calls_from_obj(parsed: Any) -> list[ToolCall]:
    if isinstance(parsed, dict) and "tool_calls" in parsed:
        parsed = parsed["tool_calls"]
    if isinstance(parsed, dict) and "name" in parsed and (
        "arguments" in parsed or "parameters" in parsed
    ):
        parsed = [parsed]
    if not isinstance(parsed, list):
        return []
    calls: list[ToolCall] = []
    for index, item in enumerate(parsed):
        if not isinstance(item, dict) or "name" not in item:
            return []
        arguments = item.get("arguments", item.get("parameters", {}))
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                arguments = {"_raw": arguments}
        if not isinstance(arguments, dict):
            arguments = {}
        calls.append(ToolCall(id=f"recovered_{index}", name=str(item["name"]), arguments=arguments))
    return calls
