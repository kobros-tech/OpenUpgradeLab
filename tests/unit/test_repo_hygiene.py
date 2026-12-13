"""The repository holds engine, tests, schemas, templates, docs and CI only (design 3.2, 14.1)."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"}
FORBIDDEN_SUFFIXES = {".psql", ".dump", ".sql", ".bundle"}
FORBIDDEN_NAMES = {"history.jsonl"}
FORBIDDEN_DIRS = {"out", "work", "reports", "versions"}
TEXT_SUFFIXES = {".py", ".md", ".yml", ".yaml", ".toml", ".json", ".txt"}
SECRET = re.compile(
    r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY)"
)


def repo_files():
    for path in ROOT.rglob("*"):
        if any(
            part in SKIP_DIRS or part.endswith(".egg-info") for part in path.relative_to(ROOT).parts
        ):
            continue
        yield path


def test_no_dumps_histories_or_report_directories():
    bad = []
    for path in repo_files():
        rel = path.relative_to(ROOT)
        if path.is_file() and (path.suffix in FORBIDDEN_SUFFIXES or path.name in FORBIDDEN_NAMES):
            bad.append(str(rel))
        if path.is_dir() and path.name in FORBIDDEN_DIRS:
            bad.append(str(rel))
    assert bad == []


def test_no_version_specific_directories():
    version_dir = re.compile(r"^\d+\.\d+$")
    bad = [
        str(p.relative_to(ROOT)) for p in repo_files() if p.is_dir() and version_dir.match(p.name)
    ]
    assert bad == []


def test_no_secrets_in_text_files():
    hits = []
    for path in repo_files():
        if path.is_file() and path.suffix in {
            ".py",
            ".md",
            ".yml",
            ".yaml",
            ".toml",
            ".json",
            ".txt",
        }:
            if SECRET.search(path.read_text(encoding="utf-8", errors="ignore")):
                hits.append(str(path.relative_to(ROOT)))
    assert hits == []


def test_gitignore_blocks_runtime_artifacts():
    text = (ROOT / ".gitignore").read_text()
    for pattern in ("out/", "work/", "reports/", "history.jsonl", "*.psql", "*.dump", "*.bundle"):
        assert pattern in text


def test_only_expected_files_are_tracked_when_a_repository_exists():
    if not (ROOT / ".git").exists():
        return
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    for name in tracked:
        assert Path(name).suffix not in FORBIDDEN_SUFFIXES
        assert Path(name).name not in FORBIDDEN_NAMES
