"""Cron and event-triggered saved prompts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from open_agent_stack.memory.store import MemoryStore
from open_agent_stack.runtime.team import AgentTeam


@dataclass
class Routine:
    id: str
    prompt: str
    agent: str
    enabled: bool = True
    cron: str | None = None
    event: str | None = None


def load_routines(path: Path) -> list[Routine]:
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = data.get("routines") or []
    return [Routine(**item) for item in items]


def cron_matches(expr: str, when: datetime) -> bool:
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError(f"Cron must have 5 fields: {expr}")
    minute, hour, day, month, weekday = fields
    values = [when.minute, when.hour, when.day, when.month, when.weekday()]
    # datetime.weekday(): Monday=0. Cron Sunday=0. Convert.
    cron_weekday = (when.weekday() + 1) % 7
    values[4] = cron_weekday
    specs = [minute, hour, day, month, weekday]
    return all(_field_matches(spec, value) for spec, value in zip(specs, values, strict=True))


def _field_matches(spec: str, value: int) -> bool:
    if spec == "*":
        return True
    for part in spec.split(","):
        if "-" in part:
            start, end = part.split("-", 1)
            if int(start) <= value <= int(end):
                return True
        elif part.isdigit() and int(part) == value:
            return True
    return False


class RoutineEngine:
    def __init__(self, team: AgentTeam, store: MemoryStore, routines: list[Routine]) -> None:
        self.team = team
        self.store = store
        self.routines = routines
        self._last_cron_key: dict[str, str] = {}

    def get(self, routine_id: str) -> Routine:
        for routine in self.routines:
            if routine.id == routine_id:
                return routine
        raise KeyError(routine_id)

    async def run(self, routine: Routine, payload: str = "") -> str:
        prompt = routine.prompt.replace("{{payload}}", payload)
        turn = await self.team.run(prompt, agent=routine.agent)
        self.store.record_routine_run(routine.id, "ok", turn.content)
        return turn.content

    async def emit(self, event: str, payload: str = "") -> list[dict[str, Any]]:
        results = []
        for routine in self.routines:
            if routine.enabled and routine.event == event:
                output = await self.run(routine, payload=payload)
                results.append({"id": routine.id, "output": output})
        return results

    async def tick(self, when: datetime | None = None) -> list[dict[str, Any]]:
        now = when or datetime.now()
        stamp = now.strftime("%Y-%m-%d %H:%M")
        fired = []
        for routine in self.routines:
            if not routine.enabled or not routine.cron:
                continue
            if not cron_matches(routine.cron, now):
                continue
            if self._last_cron_key.get(routine.id) == stamp:
                continue
            self._last_cron_key[routine.id] = stamp
            output = await self.run(routine)
            fired.append({"id": routine.id, "output": output})
        return fired

    async def serve_forever(self, interval_seconds: float = 20) -> None:
        while True:
            await self.tick()
            await asyncio.sleep(interval_seconds)
