"""oulab/integration-manifest/v1 (design 8, 12.6)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from oulab.model.common import Document, Mode


class MergeRef(BaseModel):
    pr: int
    sha: str


class AnchorChecks(BaseModel):
    A1: bool
    A2: bool
    A3: bool
    A4: bool


class AnchorLag(BaseModel):
    commits: int | None = None
    files_by_kind: dict[str, int] = Field(default_factory=dict)


class Conflict(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    step: int
    pr: int
    path: str
    class_: Literal["generated", "module_hand", "shared", "claim", "ci"] = Field(alias="class")
    module: str | None = None
    type: Literal["content", "add_add", "delete_modify"]


class RegenerationEntry(BaseModel):
    pr: int
    module: str | None = None
    reason: Literal["conflict_generated_only", "generated_drift", "maps_or_framework_changed"]


class BuildResult(BaseModel):
    tree: str
    head: str
    preflight_tree_equal: bool


class Tools(BaseModel):
    git: str
    git_aggregator: str


class BuildEnv(BaseModel):
    identity: Literal["pinned"] = "pinned"
    dates: Literal["pinned"] = "pinned"
    target_branch: str


class IntegrationManifest(Document):
    schema_id: Literal["oulab/integration-manifest/v1"] = Field(
        "oulab/integration-manifest/v1", alias="schema"
    )
    mode: Mode
    base: str
    target_tip: str | None = None
    anchor_lag: AnchorLag | None = None
    anchor_checks: AnchorChecks | None = None
    merges: list[MergeRef] = Field(default_factory=list)
    excluded: list[MergeRef] = Field(default_factory=list)
    status: Literal["clean", "conflict", "conflict_generated_only", "invalid"]
    conflicts: list[Conflict] = Field(default_factory=list)
    regeneration_required: list[RegenerationEntry] = Field(default_factory=list)
    result: BuildResult | None = None
    tools: Tools | None = None
    env: BuildEnv | None = None
    repos_yml: str | None = None
