"""First-class PowerShell tool: pwsh -NoProfile -NonInteractive."""

from __future__ import annotations

import asyncio
import json
import shutil
from typing import Any

from open_agent_stack.models import ToolSpec
from open_agent_stack.safety.paths import WorkspaceJail
from open_agent_stack.tools.base import Tool

_BLOCKED = (
    "remove-item -recurse -force /",
    "remove-item -recurse -force c:\\",
    "format-volume",
    "stop-computer",
    "restart-computer",
    "rm -rf /",
    "mkfs",
    ":(){",
    "dd if=",
    "shutdown",
    "reboot",
)


def powershell_tool(
    jail: WorkspaceJail,
    timeout_seconds: int,
    executable: str = "pwsh",
) -> Tool:
    async def run(args: dict[str, Any]) -> str:
        command = str(args.get("command") or "").strip()
        script = str(args.get("script") or "").strip()
        if not command and not script:
            return _result(ok=False, error="Provide command or script.")
        if command and script:
            return _result(ok=False, error="Provide command or script, not both.")

        source = command or script
        lowered = source.lower()
        if any(token in lowered for token in _BLOCKED):
            return _result(ok=False, error="Command blocked by safety policy.")

        pwsh = shutil.which(executable) or executable
        cwd = jail.resolve(str(args.get("cwd") or "."))
        timeout = int(args.get("timeout_seconds") or timeout_seconds)
        timeout = max(1, min(timeout, max(timeout_seconds, 1) * 4))
        want_json = bool(args.get("json", True))
        script_args = args.get("arguments") or []
        if isinstance(script_args, str):
            script_args = [script_args]
        if not isinstance(script_args, list):
            script_args = []

        argv = [pwsh, "-NoProfile", "-NonInteractive"]
        if script:
            script_path = jail.resolve(script)
            if not script_path.is_file():
                return _result(ok=False, error=f"Script not found: {script}")
            argv.extend(["-File", str(script_path), *[str(item) for item in script_args]])
        else:
            payload = command
            if want_json and "convertto-json" not in lowered:
                payload = (
                    "$ErrorActionPreference = 'Stop'; "
                    f"$oas = & {{ {command} }}; "
                    "$oas | ConvertTo-Json -Compress -Depth 8"
                )
            argv.extend(["-Command", payload])

        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                cwd=str(cwd),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            return _result(
                ok=False,
                error=f"PowerShell executable not found: {executable}. Install pwsh.",
            )

        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except TimeoutError:
            proc.kill()
            await proc.communicate()
            return _result(ok=False, timed_out=True, error=f"Command timed out after {timeout}s.")

        stdout = stdout_b.decode("utf-8", errors="replace")[:20_000]
        stderr = stderr_b.decode("utf-8", errors="replace")[:8_000]
        parsed = _parse_json(stdout) if want_json else None
        return _result(
            ok=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=stdout,
            stderr=stderr,
            json_value=parsed,
            cwd=str(cwd),
            timed_out=False,
        )

    return Tool(
        ToolSpec(
            name="powershell",
            description=(
                "Run a PowerShell command or .ps1 script with pwsh -NoProfile -NonInteractive. "
                "Returns structured JSON. Requires approval."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Inline PowerShell to run with -Command.",
                    },
                    "script": {
                        "type": "string",
                        "description": "Path to a .ps1 file inside an allowed root.",
                    },
                    "arguments": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Arguments passed to a script.",
                    },
                    "cwd": {"type": "string"},
                    "timeout_seconds": {"type": "integer"},
                    "json": {
                        "type": "boolean",
                        "description": "When true, wrap commands with ConvertTo-Json and parse stdout.",
                    },
                },
            },
            risky=True,
        ),
        run,
    )


def _parse_json(text: str) -> Any:
    stripped = text.strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


def _result(
    *,
    ok: bool,
    exit_code: int | None = None,
    stdout: str = "",
    stderr: str = "",
    json_value: Any = None,
    cwd: str | None = None,
    timed_out: bool = False,
    error: str | None = None,
) -> str:
    payload = {
        "ok": ok,
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "json": json_value,
        "cwd": cwd,
        "timed_out": timed_out,
    }
    if error:
        payload["error"] = error
    return json.dumps(payload, ensure_ascii=False)
