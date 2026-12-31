"""HTTP API and static web chat."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from open_agent_stack.config import load_config
from open_agent_stack.routines.scheduler import RoutineEngine, load_routines
from open_agent_stack.runtime.factory import App, build_app

STATIC_DIR = Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    message: str
    agent: str | None = None
    session_id: str | None = None


class MemoryWrite(BaseModel):
    value: str
    kind: str = "fact"
    key: str | None = None


class ApprovalDecision(BaseModel):
    status: str = Field(pattern="^(approved|denied)$")


class EventRequest(BaseModel):
    payload: str = ""


def create_api(app_state: App | None = None) -> FastAPI:
    state: dict[str, Any] = {"app": app_state}

    @asynccontextmanager
    async def lifespan(_api: FastAPI):
        yield
        if state["app"] is not None and app_state is None:
            await state["app"].aclose()

    api = FastAPI(title="Open Agent Stack", version="0.1.0", lifespan=lifespan)

    def current() -> App:
        if state["app"] is None:
            config = load_config(os.environ.get("OAS_CONFIG"))
            if os.environ.get("OAS_APPROVAL_MODE") is None and config.safety.approval_mode == "prompt":
                config.safety.approval_mode = "queue"
            state["app"] = build_app(config)
        return state["app"]

    @api.get("/health")
    async def health() -> dict[str, Any]:
        app = current()
        return {
            "status": "ok",
            "model": app.config.llm.model,
            "base_url": app.config.llm.base_url,
            "primary_agent": app.config.primary_agent,
        }

    @api.get("/agents")
    async def agents() -> list[dict[str, Any]]:
        app = current()
        return [profile.model_dump() for profile in app.team.profiles.values()]

    @api.post("/chat")
    async def chat(body: ChatRequest) -> dict[str, Any]:
        app = current()
        session_id = body.session_id or app.store.create_session(body.agent or app.config.primary_agent)
        try:
            turn = await app.team.run(body.message, agent=body.agent, session_id=session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {
            "session_id": session_id,
            "agent": turn.agent,
            "content": turn.content,
            "trace": [event.model_dump() for event in turn.trace],
            "pending_approvals": turn.pending_approvals,
        }

    @api.get("/memory")
    async def memory_list() -> list[dict[str, Any]]:
        return current().store.list_memories()

    @api.post("/memory")
    async def memory_write(body: MemoryWrite) -> dict[str, Any]:
        kind = body.kind if body.kind in {"fact", "preference", "note"} else "fact"
        return await current().store.remember(body.value, kind=kind, key=body.key)  # type: ignore[arg-type]

    @api.get("/memory/recall")
    async def memory_recall(q: str) -> list[dict[str, Any]]:
        return await current().store.recall(q)

    @api.get("/skills")
    async def skills() -> list[dict[str, str]]:
        return [
            {"name": skill.name, "description": skill.description}
            for skill in current().skills.list()
        ]

    @api.get("/routines")
    async def routines() -> list[dict[str, Any]]:
        app = current()
        engine = RoutineEngine(app.team, app.store, load_routines(app.config.resolve(app.config.routines_path)))
        return [routine.__dict__ for routine in engine.routines]

    @api.post("/routines/{routine_id}/run")
    async def run_routine(routine_id: str) -> dict[str, str]:
        app = current()
        engine = RoutineEngine(app.team, app.store, load_routines(app.config.resolve(app.config.routines_path)))
        try:
            output = await engine.run(engine.get(routine_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Unknown routine") from exc
        return {"id": routine_id, "output": output}

    @api.post("/events/{name}")
    async def emit_event(name: str, body: EventRequest) -> dict[str, Any]:
        app = current()
        engine = RoutineEngine(app.team, app.store, load_routines(app.config.resolve(app.config.routines_path)))
        return {"event": name, "results": await engine.emit(name, body.payload)}

    @api.get("/approvals")
    async def approvals() -> list[dict[str, Any]]:
        return current().store.list_approvals()

    @api.post("/approvals/{approval_id}")
    async def decide(approval_id: str, body: ApprovalDecision) -> dict[str, Any]:
        app = current()
        record = app.store.get_approval(approval_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Unknown approval")
        app.store.set_approval(approval_id, body.status)
        return app.store.get_approval(approval_id) or {}

    @api.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    if STATIC_DIR.exists():
        api.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return api
