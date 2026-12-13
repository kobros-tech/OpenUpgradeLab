"""oulab/emig-report/v1 (design 9.4, 12.9). Digests are SHA-256 over oulab-digest/v1."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document

Equivalence = bool | Literal["inconclusive"]


class DigestInfo(BaseModel):
    algorithm: Literal["sha256"] = "sha256"
    canonical: Literal["oulab-digest/v1"] = "oulab-digest/v1"
    postgres_major: int | None = None


class EmigBuild(BaseModel):
    manifest_hash: str
    tree: str


class VolatileColumn(BaseModel):
    table: str
    column: str


class VolatileSet(BaseModel):
    columns: list[VolatileColumn] = Field(default_factory=list)
    tables_on_runtime_list: list[str] = Field(default_factory=list)
    tables_not_on_runtime_list: list[str] = Field(default_factory=list)


class ScopedEquivalence(BaseModel):
    scope: str
    tables: list[str] = Field(default_factory=list)
    row_filters: list[str] = Field(default_factory=list)
    arms: dict[str, Equivalence] = Field(default_factory=dict)


class Difference(BaseModel):
    arm: str
    kind: str
    table: str | None = None
    rows_differ: int | None = None


class Compared(BaseModel):
    schemas: int = 0
    tables: int = 0
    columns: int = 0


class EmigScope(BaseModel):
    id: str
    arms: list[str] = Field(default_factory=list)
    volatile_set: VolatileSet = Field(default_factory=VolatileSet)
    full_equivalence: dict[str, Equivalence] = Field(default_factory=dict)
    scoped_equivalence: list[ScopedEquivalence] = Field(default_factory=list)
    differences: list[Difference] = Field(default_factory=list)
    compared: Compared = Field(default_factory=Compared)


class EmigDecision(BaseModel):
    staged_allowed: bool
    reason: str


class EmigReport(Document):
    schema_id: Literal["oulab/emig-report/v1"] = Field("oulab/emig-report/v1", alias="schema")
    digest: DigestInfo = Field(default_factory=DigestInfo)
    build: EmigBuild
    scopes: list[EmigScope] = Field(default_factory=list)
    decision: EmigDecision
