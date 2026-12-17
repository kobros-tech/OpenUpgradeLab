"""Command line interface (design 13).

R0 provides the command surface only. Every stage command reports honestly that it is not
implemented yet and exits non-zero: the engine never reports success without evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from oulab import __version__
from oulab.collect import CollectError, collect, write_snapshot
from oulab.config import ConfigError, github_token, load_config
from oulab.exitcodes import ExitCode
from oulab.paths import PathGuardError, assert_outside_git_worktree
from oulab.sources.git import Git, GitError
from oulab.sources.github import GitHubClient, GitHubError

# command name -> (help text, phase that implements it)
COMMANDS: dict[str, tuple[str, str]] = {
    "collect": ("collect sources into an immutable Snapshot", "R1"),  # implemented in R1
    "analyze": ("derive module states and the dependency graphs", "R2, R3"),
    "plan": ("select PRs, reduce to maximal heads, choose base modes", "R3, R4"),
    "integrate": ("preflight and build a SHA-pinned integration", "R4"),
    "verify": ("run the full-set migration and evaluate criteria F1 to F10", "R5"),
    "emig": ("run the E-MIG full-versus-staged experiment", "R6"),
    "measure": ("compute metrics, comparability and regressions", "R7"),
    "export": ("write reports, JUnit, graph and history exports", "R7"),
    "run": ("run the pipeline collect through export", "R8"),
    "clean": ("drop only databases carrying the engine marker", "R5"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oulab",
        description="OpenUpgradeLab: evidence-based progress and integration for OpenUpgrade.",
    )
    parser.add_argument("--version", action="version", version=f"oulab {__version__}")
    parser.add_argument("--config", type=Path, help="transition configuration file")
    parser.add_argument("--workdir", type=Path, help="work area (outside any Git repository)")
    parser.add_argument("--out", type=Path, help="output directory (outside any Git repository)")
    parser.add_argument("--history-from", help="path or location of an earlier history.jsonl")
    parser.add_argument("--offline", action="store_true", help="never touch the network")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--log-level", default="INFO", help="logging level")
    parser.add_argument(
        "--require-complete", action="store_true", help="fail when input collection was partial"
    )
    parser.add_argument("--max-stale-days", type=int, help="fail on input older than this")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
    for name, (helptext, _phase) in COMMANDS.items():
        sub.add_parser(name, help=helptext, description=helptext)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits 0 for --help and --version, 2 for usage errors
        code = exc.code if isinstance(exc.code, int) else 1
        return code if code == 0 else int(ExitCode.USAGE_OR_CONFIG)

    try:
        for label, value in (("--workdir", args.workdir), ("--out", args.out)):
            if value is not None:
                assert_outside_git_worktree(value, label=label)
        if args.config is not None:
            load_config(args.config)
    except (PathGuardError, ConfigError) as exc:
        print(f"oulab: error: {exc}", file=sys.stderr)
        return int(ExitCode.USAGE_OR_CONFIG)

    if args.command == "collect":
        return _collect(args)

    _helptext, phase = COMMANDS[args.command]
    print(
        f"oulab: '{args.command}' is not implemented yet (planned in {phase}); no result was produced.",
        file=sys.stderr,
    )
    return int(ExitCode.USAGE_OR_CONFIG)


def _collect(args: argparse.Namespace) -> int:
    for flag, value in (
        ("--config", args.config),
        ("--workdir", args.workdir),
        ("--out", args.out),
    ):
        if value is None:
            print(f"oulab: error: collect needs {flag}", file=sys.stderr)
            return int(ExitCode.USAGE_OR_CONFIG)
    if args.offline:
        print("oulab: error: collect needs the network; --offline was given", file=sys.stderr)
        return int(ExitCode.USAGE_OR_CONFIG)
    cfg = load_config(args.config)
    client = GitHubClient(token=github_token(), cache_dir=args.workdir / "http-cache")
    try:
        snapshot = collect(cfg, git=Git(), github=client, workdir=args.workdir)
        directory = write_snapshot(args.out, snapshot)
    except (CollectError, GitError, GitHubError) as exc:
        print(f"oulab: error: {exc}", file=sys.stderr)
        return int(ExitCode.USAGE_OR_CONFIG)
    done = snapshot.completeness
    summary = {
        "snapshot": str(directory / "snapshot.yml"),
        "snapshot_id": snapshot.snapshot_id,
        "complete": done.complete,
        "authenticated": done.github.authenticated,
        "quota_remaining": done.github.quota_remaining,
        "pr_refs_total": done.pr_refs_total,
        "prs_in_scope": done.prs_in_scope,
        "prs_without_metadata": done.prs_without_metadata,
        "missing_fields": done.missing_fields,
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for key, value in summary.items():
            print(f"{key}: {value}")
    if not done.complete:
        print(
            "oulab: warning: the Snapshot is incomplete; missing fields are unknown, not negative",
            file=sys.stderr,
        )
        if args.require_complete:
            return int(ExitCode.INCOMPLETE_INPUT)
    return int(ExitCode.OK)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
