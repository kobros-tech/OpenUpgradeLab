"""oulab/dependency-graph/v1: module graph and PR graph, kept separate (design 6, 7, 12.5)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from oulab.model.common import Document


class ModuleNode(BaseModel):
    id: str
    kind: str  # in_scope, no_migration, new_in_target, renamed, merged, removed, external, ...
    alias_of: str | None = None


class ModuleEdge(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: str = Field(alias="from")
    to: str
    type: str = "depends"
    resolved_to: str | None = None
    via: str | None = None  # renamed or merged when an apriori mapping was applied
    status: str = "unknown"


class ModuleGraph(BaseModel):
    nodes: list[ModuleNode] = Field(default_factory=list)
    edges: list[ModuleEdge] = Field(default_factory=list)
    cycle_groups: list[list[str]] = Field(default_factory=list)


class PrNode(BaseModel):
    id: int
    head_sha: str
    foreign_base: bool = False


class PrEdge(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: str | int = Field(alias="from")
    to: int
    # `mentioned` is a warning only and never an inclusion or a dependency (design 7.1).
    type: Literal[
        "contains", "shares_commits", "equivalent_commits", "declared_depends", "mentioned"
    ]


class ModuleRelationEdge(BaseModel):
    pr: int
    module: str
    provenance: Literal["owned", "shared_commit", "via_helper"]
    kinds: list[str] = Field(default_factory=list)


class PrGraph(BaseModel):
    nodes: list[PrNode] = Field(default_factory=list)
    edges: list[PrEdge] = Field(default_factory=list)
    module_relation: list[ModuleRelationEdge] = Field(default_factory=list)


class DependencyGraph(Document):
    schema_id: Literal["oulab/dependency-graph/v1"] = Field(
        "oulab/dependency-graph/v1", alias="schema"
    )
    module_graph: ModuleGraph
    pr_graph: PrGraph
