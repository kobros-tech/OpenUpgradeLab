"""oulab/metrics/v1 (design 10, 12.8)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document, Mode


class ComparabilityKey(BaseModel):
    transition: str
    mode: Mode
    universe_hash: str
    runner_class: str | None = None


class Counts(BaseModel):
    confirmed_positive: int = 0
    confirmed_negative: int = 0
    unknown_status: int = 0
    unknown_membership: int = 0
    excluded: int = 0


class MetricRecord(BaseModel):
    # A point value is published only when no input is unknown (design 10.5).
    value: float | None = None
    bounds: tuple[float, float] | None = None
    counts: Counts = Field(default_factory=Counts)
    formula: str
    evidence: list[str] = Field(default_factory=list)


class Metrics(Document):
    schema_id: Literal["oulab/metrics/v1"] = Field("oulab/metrics/v1", alias="schema")
    metric_definition_version: int
    comparability_key: ComparabilityKey
    metrics: dict[str, MetricRecord] = Field(default_factory=dict)
