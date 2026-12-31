from __future__ import annotations

from datetime import datetime

import pytest

from open_agent_stack.llm.mock import ScriptedClient
from open_agent_stack.models import ChatResult
from open_agent_stack.routines.scheduler import Routine, RoutineEngine, cron_matches, load_routines
from open_agent_stack.runtime.factory import build_app


def test_cron_matches_weekday_range() -> None:
    monday = datetime(2026, 3, 2, 9, 0)  # Monday
    sunday = datetime(2026, 3, 1, 9, 0)
    assert cron_matches("0 9 * * 1-5", monday)
    assert not cron_matches("0 9 * * 1-5", sunday)


def test_load_routines(project_root) -> None:
    routines = load_routines(project_root / "config" / "routines.yaml")
    ids = {routine.id for routine in routines}
    assert "morning-brief" in ids
    assert "on-listing-saved" in ids


@pytest.mark.asyncio
async def test_event_routine_runs_saved_prompt(config) -> None:
    client = ScriptedClient([ChatResult(content="fit looks strong")])
    app = build_app(config, client=client)
    try:
        engine = RoutineEngine(
            app.team,
            app.store,
            [
                Routine(
                    id="on-save",
                    event="job.listing.saved",
                    agent="researcher",
                    prompt="Review {{payload}}",
                )
            ],
        )
        results = await engine.emit("job.listing.saved", payload="Acme architect")
        assert results[0]["output"] == "fit looks strong"
    finally:
        app.store.close()
