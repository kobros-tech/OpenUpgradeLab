"""oulab/history/v1: one append-only line per run, stored outside the repository (design 14.2)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document
from oulab.model.metrics import ComparabilityKey


class ModuleDigest(BaseModel):
    migration: str
    integration: str
    validation: str
    work_fp: str | None = None
    combined_fp: str | None = None


class HistoryEntry(Document):
    schema_id: Literal["oulab/history/v1"] = Field("oulab/history/v1", alias="schema")
    run_id: str
    observed_at: datetime
    comparability_key: ComparabilityKey
    metrics: dict[str, float | None] = Field(default_factory=dict)
    modules: dict[str, ModuleDigest] = Field(default_factory=dict)
