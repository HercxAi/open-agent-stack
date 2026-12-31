"""Load YAML config and environment overrides."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    base_url: str = "http://127.0.0.1:11434/v1"
    api_key: str = "ollama"
    model: str = "llama3.2"
    timeout_seconds: float = 120
    temperature: float = 0.2
    max_tokens: int = 2048


class EmbeddingConfig(BaseModel):
    backend: str = "auto"
    model: str = "nomic-embed-text"
    dimensions: int = 256


class RuntimeConfig(BaseModel):
    max_steps: int = 12
    workspace: str = "."
    data_dir: str = "data"


class MemoryConfig(BaseModel):
    sqlite_path: str = "data/memory.db"
    recall_limit: int = 6


class SearchConfig(BaseModel):
    searxng_url: str = "http://127.0.0.1:8080"
    timeout_seconds: float = 15


class BrowserConfig(BaseModel):
    enabled: bool = True
    headless: bool = True
    timeout_ms: int = 15000


class SafetyConfig(BaseModel):
    approval_mode: str = "prompt"
    risky_tools: list[str] = Field(
        default_factory=lambda: [
            "shell",
            "powershell",
            "file_delete",
            "send_message",
            "browser_click",
            "mcp_call",
        ]
    )
    shell_timeout_seconds: int = 20
    powershell_timeout_seconds: int = 30
    powershell_executable: str = "pwsh"
    powershell_allow_home: bool = False
    allow_private_network: bool = False
    max_fetch_bytes: int = 500_000


class MCPServerConfig(BaseModel):
    name: str
    command: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)


class AppConfig(BaseModel):
    llm: LLMConfig = Field(default_factory=LLMConfig)
    embeddings: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    search: SearchConfig = Field(default_factory=SearchConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    mcp_servers: list[MCPServerConfig] = Field(default_factory=list)
    skills_dir: str = "skills"
    agents_dir: str = "config/agents"
    routines_path: str = "config/routines.yaml"
    primary_agent: str = "coordinator"
    root: Path = Field(default_factory=lambda: Path.cwd())

    def resolve(self, path: str | Path) -> Path:
        candidate = Path(path)
        if candidate.is_absolute():
            return candidate
        return (self.root / candidate).resolve()


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "config" / "default.yaml").exists():
            return candidate
        if (candidate / "pyproject.toml").exists() and (candidate / "src").exists():
            return candidate
    return current


def load_config(path: str | Path | None = None, root: Path | None = None) -> AppConfig:
    project_root = root or find_project_root()
    config_path = Path(path) if path else Path(os.environ.get("OAS_CONFIG", "config/default.yaml"))
    if not config_path.is_absolute():
        config_path = project_root / config_path

    raw: dict[str, Any] = {}
    if config_path.exists():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"Config file must be a mapping: {config_path}")
        raw = loaded

    config = AppConfig.model_validate(raw)
    config.root = project_root
    _apply_env(config)
    return config


def _apply_env(config: AppConfig) -> None:
    mapping = {
        "OAS_LLM_BASE_URL": ("llm", "base_url"),
        "OAS_LLM_API_KEY": ("llm", "api_key"),
        "OAS_LLM_MODEL": ("llm", "model"),
        "OAS_EMBEDDING_MODEL": ("embeddings", "model"),
        "OAS_EMBEDDING_BACKEND": ("embeddings", "backend"),
        "OAS_SEARXNG_URL": ("search", "searxng_url"),
        "OAS_APPROVAL_MODE": ("safety", "approval_mode"),
        "OAS_DATA_DIR": ("runtime", "data_dir"),
    }
    for env_name, (section, field) in mapping.items():
        value = os.environ.get(env_name)
        if value:
            setattr(getattr(config, section), field, value)
    if os.environ.get("OAS_DATA_DIR"):
        data_dir = os.environ["OAS_DATA_DIR"]
        config.runtime.data_dir = data_dir
        config.memory.sqlite_path = str(Path(data_dir) / "memory.db")
