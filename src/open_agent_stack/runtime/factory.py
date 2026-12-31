"""Wire config, model client, memory, tools, and the agent team."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from open_agent_stack.config import AppConfig, load_config
from open_agent_stack.llm.client import ChatClient, OpenAICompatClient
from open_agent_stack.memory.embeddings import build_embedder
from open_agent_stack.memory.store import MemoryStore
from open_agent_stack.runtime.loop import AgentRuntime
from open_agent_stack.runtime.profiles import load_profiles
from open_agent_stack.runtime.team import AgentTeam
from open_agent_stack.safety.approvals import ApprovalGate, PromptFn
from open_agent_stack.safety.paths import WorkspaceJail
from open_agent_stack.skills.loader import SkillLibrary
from open_agent_stack.tools.browser import browser_tools
from open_agent_stack.tools.builtin import (
    delegate_tool,
    memory_tools,
    send_message_tool,
    skill_tools,
)
from open_agent_stack.tools.files import file_tools
from open_agent_stack.tools.mcp import MCPHub, mcp_tools
from open_agent_stack.tools.powershell import powershell_tool
from open_agent_stack.tools.registry import ToolRegistry
from open_agent_stack.tools.shell import shell_tool
from open_agent_stack.tools.web import web_tools


@dataclass
class App:
    config: AppConfig
    client: ChatClient
    store: MemoryStore
    skills: SkillLibrary
    registry: ToolRegistry
    runtime: AgentRuntime
    team: AgentTeam
    mcp: MCPHub
    owns_client: bool = False

    async def aclose(self) -> None:
        await self.mcp.close()
        self.store.close()
        if self.owns_client and isinstance(self.client, OpenAICompatClient):
            await self.client.aclose()


def build_app(
    config: AppConfig | None = None,
    client: ChatClient | None = None,
    approval_prompt: PromptFn | None = None,
    agents_dir: str | Path | None = None,
) -> App:
    config = config or load_config()
    owns_client = client is None
    llm_client: ChatClient
    remote: OpenAICompatClient | None
    if client is None:
        remote = OpenAICompatClient(config.llm)
        llm_client = remote
    else:
        llm_client = client
        remote = client if isinstance(client, OpenAICompatClient) else None

    sqlite_path = config.resolve(config.memory.sqlite_path)
    embedder = build_embedder(config, remote)
    store = MemoryStore(sqlite_path, embedder)
    skills = SkillLibrary(config.resolve(config.skills_dir))
    jail = WorkspaceJail(config.resolve(config.runtime.workspace))
    extra_roots = [Path.home()] if config.safety.powershell_allow_home else []
    powershell_jail = WorkspaceJail(config.resolve(config.runtime.workspace), extra_roots=extra_roots)
    gate = ApprovalGate(
        mode=config.safety.approval_mode,
        risky_tools=config.safety.risky_tools,
        store=store,
        prompt=approval_prompt,
    )
    registry = ToolRegistry(gate)
    mcp = MCPHub(config.mcp_servers)

    for tool in file_tools(jail):
        registry.add(tool)
    registry.add(shell_tool(jail, config.safety.shell_timeout_seconds))
    registry.add(
        powershell_tool(
            powershell_jail,
            config.safety.powershell_timeout_seconds,
            executable=config.safety.powershell_executable,
        )
    )
    for tool in web_tools(config.search, config.safety):
        registry.add(tool)
    for tool in browser_tools(config.browser):
        registry.add(tool)
    for tool in memory_tools(store, config.memory.recall_limit):
        registry.add(tool)
    for tool in skill_tools(skills):
        registry.add(tool)
    registry.add(send_message_tool(store))
    for tool in mcp_tools(mcp):
        registry.add(tool)

    profiles = load_profiles(config.resolve(agents_dir or config.agents_dir))
    runtime = AgentRuntime(
        client=llm_client,
        registry=registry,
        skills=skills,
        store=store,
        max_steps=config.runtime.max_steps,
        default_model=config.llm.model,
    )
    team = AgentTeam(runtime, profiles, config.primary_agent)
    registry.add(delegate_tool(team.delegate, team.specialists()))
    return App(
        config=config,
        client=llm_client,
        store=store,
        skills=skills,
        registry=registry,
        runtime=runtime,
        team=team,
        mcp=mcp,
        owns_client=owns_client,
    )
