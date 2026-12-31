"""Workspace-jailed file tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from open_agent_stack.models import ToolSpec
from open_agent_stack.safety.paths import WorkspaceJail
from open_agent_stack.tools.base import Tool


def file_tools(jail: WorkspaceJail) -> list[Tool]:
    async def file_read(args: dict[str, Any]) -> str:
        path = jail.resolve(str(args["path"]))
        if not path.is_file():
            return f"Not a file: {args['path']}"
        text = path.read_text(encoding="utf-8", errors="replace")
        limit = int(args.get("max_chars") or 20_000)
        if len(text) > limit:
            return text[:limit] + f"\n...[truncated {len(text) - limit} chars]"
        return text

    async def file_write(args: dict[str, Any]) -> str:
        path = jail.resolve(str(args["path"]))
        path.parent.mkdir(parents=True, exist_ok=True)
        content = str(args.get("content") or "")
        path.write_text(content, encoding="utf-8")
        return f"Wrote {len(content)} chars to {path.relative_to(jail.root)}"

    async def file_list(args: dict[str, Any]) -> str:
        path = jail.resolve(str(args.get("path") or "."))
        if not path.exists():
            return f"Path not found: {args.get('path')}"
        if path.is_file():
            return path.name
        entries = sorted(path.iterdir(), key=lambda item: item.name)
        lines = []
        for entry in entries[:200]:
            suffix = "/" if entry.is_dir() else ""
            lines.append(f"{entry.name}{suffix}")
        return "\n".join(lines) or "(empty)"

    async def file_delete(args: dict[str, Any]) -> str:
        path = jail.resolve(str(args["path"]))
        if path.is_dir():
            return "Refusing to delete a directory."
        if not path.exists():
            return f"Already absent: {args['path']}"
        path.unlink()
        return f"Deleted {Path(args['path'])}"

    return [
        Tool(
            ToolSpec(
                name="file_read",
                description="Read a UTF-8 text file inside the workspace.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "max_chars": {"type": "integer"},
                    },
                    "required": ["path"],
                },
            ),
            file_read,
        ),
        Tool(
            ToolSpec(
                name="file_write",
                description="Write a UTF-8 text file inside the workspace.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                },
            ),
            file_write,
        ),
        Tool(
            ToolSpec(
                name="file_list",
                description="List files in a workspace directory.",
                parameters={
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                },
            ),
            file_list,
        ),
        Tool(
            ToolSpec(
                name="file_delete",
                description="Delete a file inside the workspace. Requires approval.",
                parameters={
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
                risky=True,
            ),
            file_delete,
        ),
    ]
