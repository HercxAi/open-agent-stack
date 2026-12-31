from __future__ import annotations

import pytest

from open_agent_stack.llm.mock import ScriptedClient
from open_agent_stack.models import ChatResult, ToolCall
from open_agent_stack.runtime.factory import build_app


@pytest.mark.asyncio
async def test_tool_loop_reads_file_then_answers(app, scripted: ScriptedClient, config) -> None:
    workspace = config.resolve(config.runtime.workspace)
    (workspace / "notes.txt").write_text("ship the draft", encoding="utf-8")
    scripted.responses = [
        ChatResult(tool_calls=[ToolCall(id="1", name="file_read", arguments={"path": "notes.txt"})]),
        ChatResult(content="The note says: ship the draft"),
    ]
    turn = await app.team.run("What is in notes.txt?", agent="coordinator")
    assert "ship the draft" in turn.content
    tool_messages = [message for message in turn.messages if message.role == "tool"]
    assert tool_messages
    assert "untrusted" in (tool_messages[0].content or "")


@pytest.mark.asyncio
async def test_coordinator_delegates_to_researcher(config) -> None:
    client = ScriptedClient(
        [
            ChatResult(
                tool_calls=[
                    ToolCall(
                        id="1",
                        name="delegate",
                        arguments={"agent": "researcher", "task": "Summarize local notes"},
                    )
                ]
            ),
            ChatResult(content="Research brief: notes are empty."),
            ChatResult(content="Here is the brief from research."),
        ]
    )
    app = build_app(config, client=client)
    try:
        turn = await app.team.run("Ask research for a brief", agent="coordinator")
        assert "brief" in turn.content.lower()
        names = [event.detail.get("name") for event in turn.trace if event.kind == "tool_call"]
        assert "delegate" in names
    finally:
        app.store.close()
