"""Shared envelope and vocabularies (design 12.1, 5, 8)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Provenance(StrEnum):
    OBSERVED = "observed"
    INFERRED = "inferred"
    MISSING = "missing"


class Mode(StrEnum):
    TIP = "tip"
    ANCHOR = "anchor"


class SourcedStr(BaseModel):
    """A value with provenance. A missing value is never read as a negative (design 7.5)."""

    value: str | None = None
    provenance: Provenance


class SourcedBool(BaseModel):
    value: bool | None = None
    provenance: Provenance


class EngineInfo(BaseModel):
    version: str
    git_sha: str | None = None


class TransitionRef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: str = Field(alias="from")
    to: str


class Document(BaseModel):
    """Envelope of every file: schema id, generation time, engine, transition, snapshot id."""

    model_config = ConfigDict(populate_by_name=True)

    schema_id: str = Field(alias="schema")
    generated_at: datetime
    engine: EngineInfo
    transition: TransitionRef
    snapshot_id: str | None = None

    def to_json(self) -> str:
        return self.model_dump_json(by_alias=True, indent=2)
