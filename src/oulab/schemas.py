"""Generate and check the committed JSON Schemas (design 12.1).

Run `python -m oulab.schemas --write` to regenerate and `python -m oulab.schemas --check` in CI.
Schemas are generated from the models; the check fails when the two differ.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import BaseModel

from oulab.model.emig import EmigReport
from oulab.model.graph import DependencyGraph
from oulab.model.history import HistoryEntry
from oulab.model.manifest import IntegrationManifest
from oulab.model.metrics import Metrics
from oulab.model.module_state import ModuleState
from oulab.model.plan import MigrationPlan
from oulab.model.run_result import RunResult
from oulab.model.snapshot import Snapshot

REGISTRY: dict[str, type[BaseModel]] = {
    "snapshot": Snapshot,
    "module-state": ModuleState,
    "dependency-graph": DependencyGraph,
    "migration-plan": MigrationPlan,
    "integration-manifest": IntegrationManifest,
    "run-result": RunResult,
    "metrics": Metrics,
    "history": HistoryEntry,
    "emig-report": EmigReport,
}
MAJOR = "v1"


def default_schema_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "schemas"


def render(model: type[BaseModel]) -> str:
    schema = model.model_json_schema(by_alias=True)
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def filename(name: str) -> str:
    return f"{name}.{MAJOR}.schema.json"


def write_all(directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, model in REGISTRY.items():
        path = directory / filename(name)
        path.write_text(render(model), encoding="utf-8")
        written.append(path)
    return written


def check_all(directory: Path) -> list[str]:
    """Return a list of problems; empty means the committed schemas match the models."""
    problems = []
    expected = {filename(n) for n in REGISTRY}
    for name, model in REGISTRY.items():
        path = directory / filename(name)
        if not path.exists():
            problems.append(f"missing: {path.name}")
        elif path.read_text(encoding="utf-8") != render(model):
            problems.append(f"drift: {path.name}")
    if directory.exists():
        for extra in sorted(p.name for p in directory.glob("*.json") if p.name not in expected):
            problems.append(f"unexpected: {extra}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m oulab.schemas")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    parser.add_argument("--dir", type=Path, default=default_schema_dir())
    args = parser.parse_args(argv)
    if args.write:
        for path in write_all(args.dir):
            print(f"wrote {path}")
        return 0
    problems = check_all(args.dir)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
