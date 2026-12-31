"""Command-line interface."""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
from pathlib import Path

from open_agent_stack.config import load_config
from open_agent_stack.llm.client import OpenAICompatClient
from open_agent_stack.routines.scheduler import RoutineEngine, load_routines
from open_agent_stack.runtime.factory import build_app


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="oas", description="Open Agent Stack")
    parser.add_argument("--config", default=None, help="Path to YAML config")
    sub = parser.add_subparsers(dest="command", required=True)

    chat = sub.add_parser("chat", help="Talk to an agent")
    chat.add_argument("--agent", default=None)
    chat.add_argument("--agents-dir", default=None)
    chat.add_argument("--once", default=None, help="Run a single prompt and exit")
    chat.add_argument("--auto-approve", action="store_true")

    serve = sub.add_parser("serve", help="Start the HTTP API and web chat")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)

    sub.add_parser("doctor", help="Check model server and local files")
    sub.add_parser("agents", help="List agent profiles")
    sub.add_parser("skills", help="List skills")

    memory = sub.add_parser("memory", help="Inspect durable memory")
    memory_sub = memory.add_subparsers(dest="memory_command", required=True)
    memory_sub.add_parser("list")
    recall = memory_sub.add_parser("recall")
    recall.add_argument("query")

    routines = sub.add_parser("routines", help="List or run routines")
    routines_sub = routines.add_subparsers(dest="routines_command", required=True)
    routines_sub.add_parser("list")
    run = routines_sub.add_parser("run")
    run.add_argument("routine_id")
    emit = routines_sub.add_parser("emit")
    emit.add_argument("event")
    emit.add_argument("--payload", default="")

    args = parser.parse_args(argv)
    asyncio.run(_dispatch(args))


async def _dispatch(args: argparse.Namespace) -> None:
    if args.command == "serve":
        await _serve(args)
        return
    if args.command == "doctor":
        await _doctor(args)
        return

    config = load_config(args.config)
    if getattr(args, "auto_approve", False):
        config.safety.approval_mode = "auto"
    elif config.safety.approval_mode == "prompt":
        pass
    app = build_app(
        config,
        approval_prompt=_cli_prompt,
        agents_dir=getattr(args, "agents_dir", None),
    )
    try:
        if args.command == "chat":
            await _chat(app, args)
        elif args.command == "agents":
            for profile in app.team.profiles.values():
                print(f"{profile.name:20} {profile.role:12} {profile.description}")
        elif args.command == "skills":
            print(app.skills.catalog())
        elif args.command == "memory":
            if args.memory_command == "list":
                print(json.dumps(app.store.list_memories(), indent=2))
            else:
                print(json.dumps(await app.store.recall(args.query), indent=2))
        elif args.command == "routines":
            engine = RoutineEngine(app.team, app.store, load_routines(config.resolve(config.routines_path)))
            if args.routines_command == "list":
                for routine in engine.routines:
                    trigger = routine.cron or f"event:{routine.event}"
                    state = "on" if routine.enabled else "off"
                    print(f"{routine.id:22} {state:3} {trigger:16} {routine.agent}")
            elif args.routines_command == "run":
                print(await engine.run(engine.get(args.routine_id)))
            else:
                print(json.dumps(await engine.emit(args.event, args.payload), indent=2))
    finally:
        await app.aclose()


async def _chat(app, args: argparse.Namespace) -> None:
    agent = args.agent or app.config.primary_agent
    session_id = app.store.create_session(agent)
    if args.once:
        turn = await app.team.run(args.once, agent=agent, session_id=session_id)
        print(turn.content)
        return
    print(f"Open Agent Stack  agent={agent}  model={app.config.llm.model}")
    print("Type /quit to exit.")
    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line in {"/quit", "/exit"}:
            break
        turn = await app.team.run(line, agent=agent, session_id=session_id)
        print(f"{agent}> {turn.content}")


async def _serve(args: argparse.Namespace) -> None:
    import os

    import uvicorn

    from open_agent_stack.interfaces.api import create_api

    if args.config:
        os.environ["OAS_CONFIG"] = args.config
    api = create_api()
    host = args.host or os.environ.get("OAS_HOST", "127.0.0.1")
    port = args.port or int(os.environ.get("OAS_PORT", "8787"))
    config = uvicorn.Config(api, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()


async def _doctor(args: argparse.Namespace) -> None:
    config = load_config(args.config)
    print(f"project: {config.root}")
    print(f"model:   {config.llm.model} @ {config.llm.base_url}")
    client = OpenAICompatClient(config.llm)
    try:
        models = await client.ping()
        names = [item.get("id") for item in models.get("data", [])]
        print("server:  ok")
        print("models:  " + (", ".join(names) if names else "(none listed)"))
    except Exception as exc:  # noqa: BLE001
        print(f"server:  unreachable ({exc})")
        print("hint:    start Ollama and run: ollama pull " + config.llm.model)
        sys.exit(1)
    finally:
        await client.aclose()
    for label, path in {
        "agents": config.resolve(config.agents_dir),
        "skills": config.resolve(config.skills_dir),
        "routines": config.resolve(config.routines_path),
    }.items():
        print(f"{label}:  {'ok' if Path(path).exists() else 'missing'} ({path})")
    pwsh = shutil.which(config.safety.powershell_executable)
    print(f"pwsh:    {'ok (' + pwsh + ')' if pwsh else 'missing (optional; needed for the powershell tool)'}")


def _cli_prompt(tool: str, arguments: dict) -> bool:
    print(f"\nApproval required for {tool}: {json.dumps(arguments)}")
    answer = input("Allow? [y/N] ").strip().lower()
    return answer in {"y", "yes"}
