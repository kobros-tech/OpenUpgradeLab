"""Atomic writes and the completion marker (design 14.1, 14.2)."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

MANIFEST_NAME = "MANIFEST.sha256"


def write_atomic(path: Path, data: str | bytes) -> None:
    """Write to a temporary name in the same directory, then rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = data.encode("utf-8") if isinstance(data, str) else data
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_manifest(directory: Path) -> Path:
    """Write MANIFEST.sha256 last; its presence marks the directory as complete."""
    lines = []
    for path in sorted(p for p in directory.rglob("*") if p.is_file() and p.name != MANIFEST_NAME):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {path.relative_to(directory).as_posix()}")
    target = directory / MANIFEST_NAME
    write_atomic(target, "\n".join(lines) + "\n")
    return target
