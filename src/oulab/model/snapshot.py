"""oulab/snapshot/v1 (design 12.3, with CI claims from Phase 3 amendment F-2)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document, SourcedBool, SourcedStr


class RepoRef(BaseModel):
    repo: str
    sha: str


class TargetRef(BaseModel):
    repo: str
    branch: str
    tip_sha: str


class CoverageSummary(BaseModel):
    """Counts read from the pinned coverage file; statuses are human claims (design 4.4)."""

    rows: int
    existing: int
    new: int
    deleted: int
    status_counts: dict[str, int] = Field(default_factory=dict)


class CoverageFileRef(BaseModel):
    path: str
    blob: str | None = None
    summary: CoverageSummary | None = None


class SnapshotSources(BaseModel):
    target: TargetRef
    previous_branch_tip: str | None = None
    odoo_old: RepoRef | None = None
    odoo_new: RepoRef | None = None
    coverage_file: CoverageFileRef | None = None


class PRRecord(BaseModel):
    number: int
    head_sha: SourcedStr
    state: SourcedStr
    merged: SourcedBool
    base_ref: SourcedStr


class TrackerClaim(BaseModel):
    """A line of the tracker issue: a human claim, never evidence (design 5, 7.2)."""

    module: str  # the label of the line; see is_module
    pr: int
    repo: str | None = None
    checked: bool | None = None
    is_module: bool = True


class CiClaim(BaseModel):
    """Upstream CI results are claims, never validation evidence (a green run can test nothing)."""

    pr: int
    head_sha: str
    workflow: str
    conclusion: str | None = None
    tests_executed: int | None = None  # None means unknown


class GithubAccess(BaseModel):
    authenticated: bool
    quota_remaining: int | None = None


class Completeness(BaseModel):
    complete: bool
    github: GithubAccess
    prs_without_metadata: int = 0
    pr_refs_total: int = 0
    prs_in_scope: int = 0
    missing_fields: list[str] = Field(default_factory=list)


class Snapshot(Document):
    schema_id: Literal["oulab/snapshot/v1"] = Field("oulab/snapshot/v1", alias="schema")
    # Start of collection; every entry was observed at or after it. First-observed dates in later
    # phases are taken from this clock (design 10.4).
    observed_at: datetime
    sources: SnapshotSources
    # Every PR head from `git ls-remote` (no API quota needed, V12), keyed by PR number.
    pr_heads: dict[str, str] = Field(default_factory=dict)
    # PRs in scope (tracker-listed or numbered at least min_number) with API-derived fields.
    prs: list[PRRecord] = Field(default_factory=list)
    tracker_claims: list[TrackerClaim] = Field(default_factory=list)
    ci_claims: list[CiClaim] = Field(default_factory=list)
    completeness: Completeness
    global_fingerprint: str | None = None
