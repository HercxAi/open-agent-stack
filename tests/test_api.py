from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from open_agent_stack.interfaces.api import create_api
from open_agent_stack.llm.mock import ScriptedClient
from open_agent_stack.models import ChatResult
from open_agent_stack.runtime.factory import build_app


@pytest.fixture
def api_client(config):
    client = ScriptedClient([ChatResult(content="hello from the mock model")])
    app = build_app(config, client=client)
    api = create_api(app)
    with TestClient(api) as test_client:
        yield test_client
    app.store.close()


def test_health_and_chat(api_client: TestClient) -> None:
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    agents = api_client.get("/agents")
    names = {item["name"] for item in agents.json()}
    assert "coordinator" in names

    chat = api_client.post("/chat", json={"message": "hi", "agent": "coordinator"})
    assert chat.status_code == 200
    body = chat.json()
    assert body["content"] == "hello from the mock model"
    assert body["session_id"]

    page = api_client.get("/")
    assert page.status_code == 200
    assert "Open Agent Stack" in page.text
