"""Keep file tools inside the configured workspace."""

from __future__ import annotations

from pathlib import Path


class WorkspaceJail:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def resolve(self, user_path: str) -> Path:
        raw = Path(user_path)
        candidate = raw if raw.is_absolute() else (self.root / raw)
        resolved = candidate.resolve()
        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            raise PermissionError(f"Path escapes workspace: {user_path}") from exc
        return resolved
