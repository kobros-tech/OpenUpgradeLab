"""Collect stage (design 3.1, 7.5, 13.1): read-only sources into one immutable Snapshot.

Everything the Snapshot says is pinned by SHA and carries provenance. A field that could not be
observed is `missing`, never a negative value, and the completeness block lists what is missing.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import yaml

from oulab import __version__
from oulab.config import TransitionConfig
from oulab.export.atomic import write_atomic, write_manifest
from oulab.model.common import EngineInfo, Provenance, SourcedBool, SourcedStr, TransitionRef
from oulab.model.snapshot import (
    CiClaim,
    Completeness,
    CoverageFileRef,
    CoverageSummary,
    GithubAccess,
    PRRecord,
    RepoRef,
    Snapshot,
    SnapshotSources,
    TargetRef,
    TrackerClaim,
)
from oulab.sources.coverage_rst import parse_coverage, summarize
from oulab.sources.git import Git, GitError
from oulab.sources.github import GitHubClient, GitHubError, NotFound, PullInfo, RateLimited
from oulab.sources.tracker import parse_tracker


class CollectError(RuntimeError):
    """Collection cannot produce a meaningful Snapshot (for example the target branch is absent)."""


def github_url(repo: str) -> str:
    return f"https://github.com/{repo}.git"


def _observed(value: str) -> SourcedStr:
    return SourcedStr(value=value, provenance=Provenance.OBSERVED)


def _missing_str() -> SourcedStr:
    return SourcedStr(provenance=Provenance.MISSING)


def _snapshot_id(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()[:16]


def collect(
    cfg: TransitionConfig,
    *,
    git: Git,
    github: GitHubClient,
    workdir: Path,
    remote_url: Callable[[str], str] | None = None,
    now: datetime | None = None,
) -> Snapshot:
    started = now or datetime.now(UTC)
    remote_url = remote_url or github_url  # resolved at call time so tests can substitute it
    missing: set[str] = set()
    repo = cfg.upstream.repo
    target, previous = cfg.target_branch(), cfg.previous_branch()
    url = remote_url(repo)

    # 1. Pinned SHAs from Git alone: no API quota needed (verified V12).
    heads = git.ls_remote(url, f"refs/heads/{target}", f"refs/heads/{previous}")
    tip = heads.get(f"refs/heads/{target}")
    if tip is None:
        raise CollectError(f"branch {target} not found in {repo}")
    previous_tip = heads.get(f"refs/heads/{previous}")
    if previous_tip is None:
        missing.add("previous_branch_tip")
    pulls = {
        int(ref.split("/")[2]): sha
        for ref, sha in git.ls_remote(url, "refs/pull/*/head").items()
        if ref.split("/")[2].isdigit()
    }

    odoo_refs: dict[str, str | None] = {}
    try:
        odoo_url = remote_url(cfg.odoo.repo)
        old_ref = cfg.transition.expand(cfg.odoo.old_ref)
        new_ref = cfg.transition.expand(cfg.odoo.new_ref)
        found = git.ls_remote(odoo_url, f"refs/heads/{old_ref}", f"refs/heads/{new_ref}")
        odoo_refs = {
            "old": found.get(f"refs/heads/{old_ref}"),
            "new": found.get(f"refs/heads/{new_ref}"),
        }
    except GitError:
        odoo_refs = {"old": None, "new": None}
    for key in ("old", "new"):
        if odoo_refs.get(key) is None:
            missing.add(f"odoo_{key}_sha")

    # 2. Coverage file from a partial mirror (history complete, blobs on demand).
    mirror = workdir / "mirror" / repo.replace("/", "__")
    git.ensure_mirror(url, mirror, target)
    if git.rev_parse(mirror, tip) is None:
        git.fetch_ref(mirror, tip)
    coverage_ref = CoverageFileRef(path=cfg.coverage_path())
    blob = git.blob_oid(mirror, tip, cfg.coverage_path())
    content = git.show(mirror, tip, cfg.coverage_path()) if blob else None
    if content is None:
        missing.add("coverage_file")
    else:
        summary = summarize(parse_coverage(content.decode("utf-8", errors="replace")))
        coverage_ref = CoverageFileRef(
            path=cfg.coverage_path(), blob=blob, summary=CoverageSummary(**summary)
        )

    # 3. Tracker issue (a claim source) and the PRs in scope.
    api_ok = True
    issue_number: int | None = None
    claims: list[TrackerClaim] = []
    entries = []
    try:
        issue = github.find_tracker_issue(repo, cfg.tracker_title())
    except RateLimited:
        issue, api_ok = None, False
    except GitHubError:
        issue = None
    if issue is None:
        missing.add("tracker_issue")
    else:
        issue_number, body = issue
        entries = parse_tracker(body, repo)
        claims = [
            TrackerClaim(module=e.label, pr=e.pr, repo=e.repo, checked=e.checked, is_module=e.is_module)
            for e in entries
        ]
    tracker_prs = {e.pr for e in entries if e.repo == repo}
    min_number = cfg.pr_scope.min_number or issue_number
    in_scope = set(tracker_prs)
    if min_number is not None:
        in_scope |= {n for n in pulls if n >= min_number}

    # 4. PR records: head SHA from Git; the rest from the API when it can be observed.
    records: list[PRRecord] = []
    without_metadata = 0
    unresolved_merged = False
    infos: dict[int, PullInfo] = {}
    for number in sorted(in_scope):
        head = pulls.get(number)
        info: PullInfo | None = None
        if api_ok:
            try:
                info = github.pull(repo, number)
                infos[number] = info
            except RateLimited:
                api_ok = False
            except (NotFound, GitHubError):
                info = None
        if info is None:
            without_metadata += 1
        if info is not None:
            merged = SourcedBool(value=info.merged, provenance=Provenance.OBSERVED)
        else:
            merged = _infer_merged(git, mirror, number, head, tip)
        if merged.value is None:
            unresolved_merged = True
        records.append(
            PRRecord(
                number=number,
                head_sha=_observed(head) if head else _missing_str(),
                state=_observed(info.state) if info else _missing_str(),
                merged=merged,
                base_ref=_observed(info.base_ref) if info else _missing_str(),
            )
        )
    if without_metadata:
        missing.update({"pr.state", "pr.base_ref"})
    if unresolved_merged:
        missing.add("pr.merged")

    # 5. Upstream CI results: claims only, never validation evidence (a green run can test nothing).
    ci_claims: list[CiClaim] = []
    for number in sorted(tracker_prs):
        head = pulls.get(number)
        if head is None or not api_ok:
            continue
        try:
            for run in github.workflow_runs(repo, head):
                ci_claims.append(
                    CiClaim(pr=number, head_sha=head, workflow=run.workflow, conclusion=run.conclusion)
                )
        except RateLimited:
            api_ok = False
        except GitHubError:
            continue
    if tracker_prs and not api_ok:
        missing.add("ci_claims")

    sources = SnapshotSources(
        target=TargetRef(repo=repo, branch=target, tip_sha=tip),
        previous_branch_tip=previous_tip,
        odoo_old=RepoRef(repo=cfg.odoo.repo, sha=odoo_refs["old"]) if odoo_refs["old"] else None,
        odoo_new=RepoRef(repo=cfg.odoo.repo, sha=odoo_refs["new"]) if odoo_refs["new"] else None,
        coverage_file=coverage_ref,
    )
    snapshot_id = _snapshot_id(
        {
            "sources": sources.model_dump(mode="json"),
            "heads": {str(n): sha for n, sha in sorted(pulls.items())},
            "claims": [c.model_dump(mode="json") for c in claims],
        }
    )
    return Snapshot(
        generated_at=started,
        observed_at=started,
        engine=EngineInfo(version=__version__),
        transition=TransitionRef(**{"from": cfg.transition.from_, "to": cfg.transition.to}),
        snapshot_id=snapshot_id,
        sources=sources,
        pr_heads={str(n): sha for n, sha in sorted(pulls.items())},
        prs=records,
        tracker_claims=claims,
        ci_claims=ci_claims,
        completeness=Completeness(
            complete=not missing,
            github=GithubAccess(authenticated=github.authenticated, quota_remaining=github.quota.remaining),
            prs_without_metadata=without_metadata,
            pr_refs_total=len(pulls),
            prs_in_scope=len(in_scope),
            missing_fields=sorted(missing),
        ),
    )


def _infer_merged(git: Git, mirror: Path, number: int, head: str | None, tip: str) -> SourcedBool:
    """Ancestry proves merged; lack of ancestry proves nothing (squash merges leave none)."""
    if head is None:
        return SourcedBool(provenance=Provenance.MISSING)
    try:
        git.fetch_ref(mirror, f"refs/pull/{number}/head")
        if git.is_ancestor(mirror, head, tip) is True:
            return SourcedBool(value=True, provenance=Provenance.INFERRED)
    except GitError:
        pass
    return SourcedBool(provenance=Provenance.MISSING)


def write_snapshot(out_root: Path, snapshot: Snapshot) -> Path:
    """Write snapshot.yml under <out>/<from>-<to>/<run_id>/ and finish with MANIFEST.sha256."""
    stamp = snapshot.generated_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{stamp}-{(snapshot.snapshot_id or 'nosnap')[:8]}"
    transition = f"{snapshot.transition.from_}-{snapshot.transition.to}"
    directory = out_root / transition / run_id
    data = json.loads(snapshot.model_dump_json(by_alias=True))
    write_atomic(directory / "snapshot.yml", yaml.safe_dump(data, sort_keys=False))
    write_manifest(directory)
    return directory
