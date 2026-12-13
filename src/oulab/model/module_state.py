"""oulab/module-state/v1: three independent dimensions per module (design 5, 12.4)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document, Mode


class MigrationStatus(StrEnum):
    UNKNOWN = "unknown"
    NOT_REQUIRED = "not_required"
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    PARTIAL = "partial"
    COMPLETE = "complete"


class WorkLocation(StrEnum):
    MERGED = "merged"
    OPEN_PR = "open_pr"
    BOTH = "both"
    NONE = "none"


class WorkStrength(StrEnum):
    STRONG = "strong"
    MEDIUM = "medium"
    NONE = "none"


class Confidence(StrEnum):
    EXACT = "exact"
    HEURISTIC = "heuristic"


class ClaimAgreement(StrEnum):
    AGREES = "agrees"
    CONTRADICTS = "contradicts"
    UNSUPPORTED = "unsupported"
    ABSENT = "absent"


class IntegrationStatus(StrEnum):
    IN_BASE = "in_base"
    NOT_APPLICABLE = "not_applicable"
    NOT_ATTEMPTED = "not_attempted"
    CLEAN = "clean"
    CONFLICT_GENERATED_ONLY = "conflict_generated_only"
    CONFLICT = "conflict"
    GIT_DEPENDENCY_MISSING = "git_dependency_missing"
    EXCLUDED = "excluded"
    STALE = "stale"
    UNKNOWN = "unknown"
    REVISION_PENDING = "revision_pending"


class ValidationStatus(StrEnum):
    NONE = "none"
    LOADED = "loaded"
    UPDATED = "updated"
    COMPLETED = "completed"
    TESTED = "tested"
    ASSERTED = "asserted"
    FAILED = "failed"
    STALE = "stale"
    NO_EVIDENCE = "no_evidence"
    UNKNOWN = "unknown"


class DependencyReadiness(StrEnum):
    READY = "ready"
    WAITING = "waiting"
    UNCERTAIN = "uncertain"
    BLOCKED = "blocked"


class Relation(StrEnum):
    EXISTING = "existing"
    NEW = "new"
    RENAMED = "renamed"
    MERGED = "merged"
    REMOVED = "removed"


class RelationOutcome(StrEnum):
    L2 = "L2"
    L2N = "L2n"
    L2R = "L2r"
    L2M = "L2m"
    REMOVED_OK = "removed_ok"
    REMOVED_REFERENCED = "removed_referenced"
    UNEXPECTED_MISSING = "unexpected_missing"


class ScriptState(StrEnum):
    EXECUTED = "executed"
    INVOKED_INCOMPLETE = "invoked_incomplete"
    NOT_INVOKED = "not_invoked"
    NOT_DUE = "not_due"
    UNKNOWN = "unknown"


class OverallStatus(StrEnum):
    """Derived for display only; never an input to any metric (design 5.4)."""

    TO_DO = "to_do"
    IN_PROGRESS = "in_progress"
    PARTIAL = "partial"
    DONE = "done"
    NOTHING_TO_DO = "nothing_to_do"
    BLOCKED = "blocked"
    FAILED = "failed"
    UNKNOWN = "unknown"


class Universe(StrEnum):
    EXISTING = "existing"
    NEW = "new"
    DELETED = "deleted"


class Fingerprint(BaseModel):
    work: str
    obligation: str
    combined: str


class Timestamps(BaseModel):
    """Author, committer and first-observed dates are kept apart (design 10.4)."""

    first_authored_at: datetime | None = None
    first_committed_at: datetime | None = None
    first_observed_at: datetime | None = None
    first_validated_at: datetime | None = None
    left_censored: bool = False


class MigrationDim(BaseModel):
    status: MigrationStatus
    work_location: WorkLocation = WorkLocation.NONE
    work_strength: WorkStrength = WorkStrength.NONE
    handled_ratio: float | Literal["unknown"] = "unknown"
    confidence: Confidence = Confidence.HEURISTIC
    claim: str = "none"
    claim_agreement: ClaimAgreement = ClaimAgreement.ABSENT
    shared_impact: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)


class RevisionSubject(BaseModel):
    pr: int
    change_kind: Literal["add", "modify", "delete", "rename"]
    status: IntegrationStatus


class IntegrationDim(BaseModel):
    mode: Mode = Mode.TIP
    status: IntegrationStatus
    covering_prs: list[int] = Field(default_factory=list)
    regeneration_required: bool | Literal["unknown"] = "unknown"
    revision_subjects: list[RevisionSubject] = Field(default_factory=list)


class ScriptExecution(BaseModel):
    path: str
    state: ScriptState


class ValidationDim(BaseModel):
    status: ValidationStatus
    observed_level: str | None = None
    run_id: str | None = None
    flags: list[str] = Field(default_factory=list)
    relation_outcome: RelationOutcome | None = None
    l3_provisional: bool = True
    script_execution: list[ScriptExecution] = Field(default_factory=list)


class Overall(BaseModel):
    status: OverallStatus
    reason: str


class ModuleState(Document):
    schema_id: Literal["oulab/module-state/v1"] = Field("oulab/module-state/v1", alias="schema")
    module: str
    universe: Universe
    relation: Relation = Relation.EXISTING
    migration: MigrationDim
    integration: IntegrationDim
    validation: ValidationDim
    dependency_readiness: DependencyReadiness = DependencyReadiness.UNCERTAIN
    external_dependencies: list[str] = Field(default_factory=list)
    external_ignored: list[str] = Field(default_factory=list)
    fingerprint: Fingerprint | None = None
    timestamps: Timestamps = Field(default_factory=Timestamps)
    overall: Overall
