from __future__ import annotations

from pathlib import Path

import pytest

from open_agent_stack.config import AppConfig, load_config
from open_agent_stack.llm.mock import ScriptedClient
from open_agent_stack.runtime.factory import build_app

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project_root() -> Path:
    return ROOT


@pytest.fixture
def config(tmp_path: Path) -> AppConfig:
    cfg = load_config(ROOT / "config" / "default.yaml", root=ROOT)
    cfg.safety.approval_mode = "auto"
    cfg.embeddings.backend = "hash"
    cfg.runtime.data_dir = str(tmp_path)
    cfg.memory.sqlite_path = str(tmp_path / "memory.db")
    cfg.runtime.workspace = str(tmp_path / "workspace")
    Path(cfg.runtime.workspace).mkdir()
    cfg.browser.enabled = False
    return cfg


@pytest.fixture
def scripted() -> ScriptedClient:
    return ScriptedClient()


@pytest.fixture
def app(config: AppConfig, scripted: ScriptedClient):
    built = build_app(config, client=scripted)
    yield built
    built.store.close()
