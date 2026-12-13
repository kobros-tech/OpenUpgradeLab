"""oulab/migration-plan/v1 (design 8.5, 8.6)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document, Mode


class PlannedPr(BaseModel):
    number: int
    head_sha: str
    # revises_existing_work: added because it revises merged work of a selected module (8.6)
    reason: Literal["selected", "revises_existing_work", "stack_ancestor"] = "selected"


class Exclusion(BaseModel):
    pr: int
    reason: str


class MigrationPlan(Document):
    schema_id: Literal["oulab/migration-plan/v1"] = Field("oulab/migration-plan/v1", alias="schema")
    modes: list[Mode] = Field(default_factory=lambda: [Mode.TIP])
    selected: list[PlannedPr] = Field(default_factory=list)
    maximal_heads: list[int] = Field(default_factory=list)
    order: list[int] = Field(default_factory=list)
    exclusions: list[Exclusion] = Field(default_factory=list)
    scope_modules: list[str] = Field(default_factory=list)
    external_declared: list[str] = Field(default_factory=list)
