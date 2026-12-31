from __future__ import annotations

import pytest

from open_agent_stack.memory.embeddings import HashEmbedder
from open_agent_stack.memory.store import MemoryStore


@pytest.mark.asyncio
async def test_typed_memory_and_vector_recall(tmp_path) -> None:
    store = MemoryStore(tmp_path / "memory.db", HashEmbedder())
    await store.remember("Prefers remote work", kind="preference", key="work.location")
    await store.remember("Uses C# and .NET", kind="fact", key="skills.primary")
    hits = await store.recall("remote location preference")
    store.close()
    assert hits
    assert any("remote" in hit["value"].lower() for hit in hits)


@pytest.mark.asyncio
async def test_memory_tools(app) -> None:
    written = await app.registry.call(
        "memory_write",
        {"kind": "preference", "key": "tone", "value": "plain and direct"},
    )
    assert "plain and direct" in written
    found = await app.registry.call("memory_search", {"query": "tone preference"})
    assert "plain and direct" in found
