"""Keep file tools inside the configured workspace."""

from __future__ import annotations

from pathlib import Path


class WorkspaceJail:
    def __init__(self, root: Path, extra_roots: list[Path] | None = None) -> None:
        self.root = root.resolve()
        self.roots = [self.root, *[path.expanduser().resolve() for path in extra_roots or []]]

    def resolve(self, user_path: str) -> Path:
        raw = Path(user_path).expanduser()
        candidate = raw if raw.is_absolute() else (self.root / raw)
        resolved = candidate.resolve()
        for root in self.roots:
            try:
                resolved.relative_to(root)
                return resolved
            except ValueError:
                continue
        raise PermissionError(f"Path escapes workspace: {user_path}")
