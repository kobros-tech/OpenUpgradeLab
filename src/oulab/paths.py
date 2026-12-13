"""Path guard: outputs, work areas and dumps must never live inside a Git working tree."""

from __future__ import annotations

from pathlib import Path


class PathGuardError(ValueError):
    """Raised when a path would place runtime artifacts inside a Git working tree."""


def containing_git_worktree(path: Path) -> Path | None:
    """Return the nearest ancestor (or the path itself) that holds a .git entry, if any."""
    current = path.expanduser().resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def assert_outside_git_worktree(path: Path, *, label: str = "path") -> Path:
    """Return the resolved path, or raise if it is inside a Git working tree."""
    resolved = path.expanduser().resolve()
    worktree = containing_git_worktree(resolved)
    if worktree is not None:
        raise PathGuardError(
            f"{label} {resolved} is inside the Git working tree {worktree}; "
            "generated artifacts, dumps and work areas must stay outside any repository"
        )
    return resolved
