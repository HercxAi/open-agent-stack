"""Memory, skills, delegation, and outbox tools."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from open_agent_stack.memory.store import MemoryStore
from open_agent_stack.models import ToolSpec
from open_agent_stack.skills.loader import SkillLibrary
from open_agent_stack.tools.base import Tool

DelegateFn = Callable[[str, str], Awaitable[str]]


def memory_tools(store: MemoryStore, recall_limit: int) -> list[Tool]:
    async def memory_write(args: dict[str, Any]) -> str:
        kind = str(args.get("kind") or "fact")
        if kind not in {"fact", "preference", "note"}:
            kind = "fact"
        record = await store.remember(
            value=str(args.get("value") or ""),
            kind=kind,  # type: ignore[arg-type]
            key=str(args["key"]) if args.get("key") else None,
        )
        return f"Stored {record['kind']} {record.get('key') or record['id']}: {record['value']}"

    async def memory_search(args: dict[str, Any]) -> str:
        query = str(args.get("query") or "")
        hits = await store.recall(query, limit=int(args.get("limit") or recall_limit))
        if not hits:
            listed = store.list_memories()
            if not listed:
                return "Memory is empty."
            preview = "\n".join(
                f"- [{item['kind']}] {item.get('key') or ''}: {item['value']}" for item in listed[:recall_limit]
            )
            return "No close vector matches. Recent memories:\n" + preview
        return "\n".join(
            f"- ({hit['score']}) [{hit['kind']}] {hit.get('key') or ''}: {hit['value']}" for hit in hits
        )

    return [
        Tool(
            ToolSpec(
                name="memory_write",
                description="Store a durable fact, preference, or note.",
                parameters={
                    "type": "object",
                    "properties": {
                        "value": {"type": "string"},
                        "kind": {"type": "string", "enum": ["fact", "preference", "note"]},
                        "key": {"type": "string"},
                    },
                    "required": ["value"],
                },
            ),
            memory_write,
        ),
        Tool(
            ToolSpec(
                name="memory_search",
                description="Recall facts and preferences similar to a query.",
                parameters={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "limit": {"type": "integer"},
                    },
                    "required": ["query"],
                },
            ),
            memory_search,
        ),
    ]


def skill_tools(library: SkillLibrary) -> list[Tool]:
    async def skill_list(_args: dict[str, Any]) -> str:
        return library.catalog()

    async def skill_load(args: dict[str, Any]) -> str:
        skill = library.load(str(args.get("name") or ""))
        return f"# Skill: {skill.name}\n\n{skill.body}"

    return [
        Tool(
            ToolSpec(
                name="skill_list",
                description="List markdown skills the agent can load on demand.",
                parameters={"type": "object", "properties": {}},
            ),
            skill_list,
        ),
        Tool(
            ToolSpec(
                name="skill_load",
                description="Load a markdown skill by name.",
                parameters={
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                    "required": ["name"],
                },
            ),
            skill_load,
        ),
    ]


def delegate_tool(delegate: DelegateFn, specialists: list[str]) -> Tool:
    async def run(args: dict[str, Any]) -> str:
        agent = str(args.get("agent") or "")
        task = str(args.get("task") or "")
        if agent not in specialists:
            return f"Unknown specialist '{agent}'. Available: {', '.join(specialists) or '(none)'}"
        return await delegate(agent, task)

    return Tool(
        ToolSpec(
            name="delegate",
            description="Delegate a task to a specialist subagent and return its answer.",
            parameters={
                "type": "object",
                "properties": {
                    "agent": {"type": "string", "description": "Specialist name"},
                    "task": {"type": "string"},
                },
                "required": ["agent", "task"],
            },
        ),
        run,
    )


def send_message_tool(store: MemoryStore) -> Tool:
    async def run(args: dict[str, Any]) -> str:
        item = store.enqueue_message(
            channel=str(args.get("channel") or "local"),
            recipient=str(args.get("recipient") or ""),
            body=str(args.get("body") or ""),
        )
        return (
            f"Queued message {item['id']} to {item['recipient']} via {item['channel']}. "
            "Nothing is delivered until a connector is configured."
        )

    return Tool(
        ToolSpec(
            name="send_message",
            description="Queue an outbound message. Requires approval. Does not deliver by itself.",
            parameters={
                "type": "object",
                "properties": {
                    "channel": {"type": "string"},
                    "recipient": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["recipient", "body"],
            },
            risky=True,
        ),
        run,
    )
