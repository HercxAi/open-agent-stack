from __future__ import annotations

import json

import httpx
import pytest

from open_agent_stack.config import LLMConfig
from open_agent_stack.llm.client import (
    OpenAICompatClient,
    parse_chat_completion,
    recover_tool_calls_from_text,
)
from open_agent_stack.models import ChatMessage, ToolSpec


def test_parse_tool_calls() -> None:
    data = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "memory_search", "arguments": "{\"query\": \"role\"}"},
                        }
                    ],
                }
            }
        ]
    }
    result = parse_chat_completion(data)
    assert result.has_tool_calls
    assert result.tool_calls[0].name == "memory_search"
    assert result.tool_calls[0].arguments["query"] == "role"


def test_recover_tool_calls_from_json_text() -> None:
    calls = recover_tool_calls_from_text('{"name": "file_read", "arguments": {"path": "README.md"}}')
    assert calls[0].name == "file_read"
    assert calls[0].arguments["path"] == "README.md"


@pytest.mark.asyncio
async def test_openai_compat_client_posts_tools() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "hello"}}]},
        )

    transport = httpx.MockTransport(handler)
    http = httpx.AsyncClient(transport=transport)
    client = OpenAICompatClient(LLMConfig(base_url="http://models.local/v1"), http=http)
    result = await client.complete(
        [ChatMessage(role="user", content="hi")],
        tools=[ToolSpec(name="file_list", description="list", parameters={"type": "object"})],
    )
    await http.aclose()
    assert result.content == "hello"
    assert captured["url"].endswith("/chat/completions")
    assert captured["body"]["tools"][0]["function"]["name"] == "file_list"
