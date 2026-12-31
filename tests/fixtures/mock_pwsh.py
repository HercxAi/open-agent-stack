#!/usr/bin/env python3
"""Stand-in for pwsh used by unit tests."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path


def main() -> None:
    args = sys.argv[1:]
    log_path = os.environ.get("OAS_MOCK_PWSH_LOG")
    if log_path:
        Path(log_path).write_text(
            json.dumps({"argv": args, "cwd": os.getcwd()}),
            encoding="utf-8",
        )

    if "-NoProfile" not in args or "-NonInteractive" not in args:
        sys.stderr.write("expected -NoProfile -NonInteractive\n")
        sys.exit(2)

    if "-Command" in args:
        command = args[args.index("-Command") + 1]
        if "Start-Sleep" in command or "sleep" in command.lower() and "OAS_SLEEP" in command:
            time.sleep(5)
        if "Write-Error" in command:
            sys.stderr.write("mock error\n")
            sys.exit(1)
        payload = {
            "mock": True,
            "command": command,
            "cwd": os.getcwd(),
        }
        sys.stdout.write(json.dumps(payload))
        return

    if "-File" in args:
        script = args[args.index("-File") + 1]
        rest = args[args.index("-File") + 2 :]
        payload = {
            "mock": True,
            "script": script,
            "arguments": rest,
            "cwd": os.getcwd(),
        }
        sys.stdout.write(json.dumps(payload))
        return

    sys.stderr.write("mock pwsh: missing -Command or -File\n")
    sys.exit(2)


if __name__ == "__main__":
    main()
