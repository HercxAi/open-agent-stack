"""Primary agent plus specialist delegation."""

from __future__ import annotations

from open_agent_stack.models import AgentProfile, AgentTurn
from open_agent_stack.runtime.loop import AgentRuntime


class AgentTeam:
    def __init__(self, runtime: AgentRuntime, profiles: dict[str, AgentProfile], primary: str) -> None:
        self.runtime = runtime
        self.profiles = profiles
        self.primary = primary

    def specialists(self) -> list[str]:
        return [name for name, profile in self.profiles.items() if profile.role != "primary"]

    async def run(self, user_message: str, agent: str | None = None, session_id: str | None = None) -> AgentTurn:
        name = agent or self.primary
        if name not in self.profiles:
            known = ", ".join(self.profiles) or "(none)"
            raise KeyError(f"Unknown agent '{name}'. Known: {known}")
        return await self.runtime.run(self.profiles[name], user_message, session_id=session_id)

    async def delegate(self, agent: str, task: str) -> str:
        if agent not in self.profiles:
            return f"Unknown specialist '{agent}'."
        turn = await self.runtime.run(self.profiles[agent], task)
        return turn.content or "(specialist returned no text)"
