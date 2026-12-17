"""Hardened Git access (design 16): no prompts, no hooks, no user config, file protocol off.

Only read operations are provided; nothing here can push or write to a remote.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(RuntimeError):
    """A Git command failed or Git is unavailable."""


@dataclass
class Git:
    # Tests build local repositories and need the file protocol; production keeps it off.
    allow_file: bool = False
    timeout_s: int = 900

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env.update(
            {
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "LC_ALL": "C",
            }
        )
        return env

    def run(
        self, args: list[str], *, cwd: Path | None = None, check: bool = True
    ) -> subprocess.CompletedProcess[bytes]:
        protocol = "always" if self.allow_file else "never"
        cmd = [
            "git",
            "-c",
            f"protocol.file.allow={protocol}",
            "-c",
            f"core.hooksPath={os.devnull}",
            *args,
        ]
        try:
            proc = subprocess.run(cmd, cwd=cwd, env=self._env(), capture_output=True, timeout=self.timeout_s)
        except FileNotFoundError as exc:
            raise GitError("git is not installed") from exc
        except subprocess.TimeoutExpired as exc:
            raise GitError(f"git {' '.join(args[:2])} timed out") from exc
        if check and proc.returncode != 0:
            detail = proc.stderr.decode(errors="replace").strip().splitlines()[-1:]
            raise GitError(f"git {' '.join(args[:2])} failed: {' '.join(detail)}")
        return proc

    def ls_remote(self, url: str, *patterns: str) -> dict[str, str]:
        """Return {ref: sha} for the patterns; needs no API quota (verified V12)."""
        out = self.run(["ls-remote", url, *patterns]).stdout.decode()
        refs: dict[str, str] = {}
        for line in out.splitlines():
            sha, _, ref = line.partition("\t")
            if sha and ref:
                refs[ref] = sha
        return refs

    def ensure_mirror(self, url: str, dest: Path, branch: str) -> Path:
        """Clone (partial, no checkout, full history) or update a mirror of one branch.

        The clone is filtered by blob so history stays complete for ancestry questions while blobs
        are fetched on demand.
        """
        if (dest / ".git").exists() or (dest / "HEAD").exists():
            self.run(["fetch", "--quiet", "origin", branch], cwd=dest)
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.run(
            [
                "clone",
                "--quiet",
                "--filter=blob:none",
                "--no-checkout",
                "--single-branch",
                "--branch",
                branch,
                url,
                str(dest),
            ]
        )
        return dest

    def fetch_ref(self, repo: Path, ref: str) -> bool:
        proc = self.run(["fetch", "--quiet", "origin", ref], cwd=repo, check=False)
        return proc.returncode == 0

    def rev_parse(self, repo: Path, rev: str) -> str | None:
        proc = self.run(["rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"], cwd=repo, check=False)
        return proc.stdout.decode().strip() or None

    def blob_oid(self, repo: Path, rev: str, path: str) -> str | None:
        proc = self.run(["rev-parse", "--verify", "--quiet", f"{rev}:{path}"], cwd=repo, check=False)
        return proc.stdout.decode().strip() or None

    def show(self, repo: Path, rev: str, path: str) -> bytes | None:
        proc = self.run(["cat-file", "blob", f"{rev}:{path}"], cwd=repo, check=False)
        return proc.stdout if proc.returncode == 0 else None

    def is_ancestor(self, repo: Path, ancestor: str, descendant: str) -> bool | None:
        """True or False when both commits are present; None when an object is missing."""
        for sha in (ancestor, descendant):
            if self.run(["cat-file", "-e", f"{sha}^{{commit}}"], cwd=repo, check=False).returncode:
                return None
        proc = self.run(["merge-base", "--is-ancestor", ancestor, descendant], cwd=repo, check=False)
        if proc.returncode == 0:
            return True
        return False if proc.returncode == 1 else None
