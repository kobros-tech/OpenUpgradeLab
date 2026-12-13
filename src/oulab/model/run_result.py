"""oulab/run-result/v1 (design 9.3, 9.6, 12.7)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from oulab.model.common import Document
from oulab.model.module_state import ScriptExecution

VALIDITY_PATTERN = r"^(valid_pass|valid_fail|invalid:[a-z_]+)$"
CriterionState = Literal["pass", "fail", "not_evaluated"]
CRITERIA = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10")


class RunBuild(BaseModel):
    manifest_hash: str
    tree: str
    global_fingerprint: str | None = None


class RunScope(BaseModel):
    modules: list[str] = Field(default_factory=list)
    closed: bool
    # Declaring an external closes the scope boundary only; it never asserts readiness (6.5).
    external_declared: list[str] = Field(default_factory=list)


class ProcessInfo(BaseModel):
    exit_code: int
    duration_s: float | None = None


class TestCounts(BaseModel):
    __test__ = False  # not a pytest test class

    executed: int
    passed: int
    failed: int
    skipped: int


class ModuleTests(BaseModel):
    __test__ = False

    executed: int = 0
    passed: int = 0


class ModuleRun(BaseModel):
    level: str
    observed: list[str] = Field(default_factory=list)
    scripts: list[ScriptExecution] = Field(default_factory=list)
    tests: ModuleTests = Field(default_factory=ModuleTests)


class ArtifactRef(BaseModel):
    path: str
    sha256: str


class RunnerInfo(BaseModel):
    python: str | None = None
    postgres: str | None = None
    odoo_old: str | None = None
    odoo_new: str | None = None
    dump_sha256: str | None = None
    openupgradelib: str | None = None


class RunResult(Document):
    schema_id: Literal["oulab/run-result/v1"] = Field("oulab/run-result/v1", alias="schema")
    run_id: str
    kind: Literal["final", "stage", "emig_arm"]
    build: RunBuild
    scope: RunScope
    validity: str = Field(pattern=VALIDITY_PATTERN)
    criteria: dict[str, CriterionState] = Field(default_factory=dict)
    process: ProcessInfo
    tests: TestCounts
    modules: dict[str, ModuleRun] = Field(default_factory=dict)
    relation_outcomes: dict[str, str] = Field(default_factory=dict)
    artifacts: dict[str, ArtifactRef] = Field(default_factory=dict)
    runner: RunnerInfo = Field(default_factory=RunnerInfo)
