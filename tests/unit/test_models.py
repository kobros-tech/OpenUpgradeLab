import json

import pytest
from pydantic import ValidationError

from oulab.model.emig import EmigReport
from oulab.model.graph import DependencyGraph, PrEdge
from oulab.model.history import HistoryEntry
from oulab.model.manifest import IntegrationManifest
from oulab.model.metrics import Metrics
from oulab.model.module_state import (
    DependencyReadiness,
    IntegrationStatus,
    MigrationStatus,
    ModuleState,
    OverallStatus,
    Relation,
    RelationOutcome,
    ScriptState,
    ValidationStatus,
)
from oulab.model.plan import MigrationPlan
from oulab.model.run_result import CRITERIA, RunResult
from oulab.model.snapshot import Snapshot


def values(enum):
    return {m.value for m in enum}


def roundtrip(model, payload):
    obj = model.model_validate(payload)
    again = model.model_validate_json(obj.model_dump_json(by_alias=True))
    assert again == obj
    return obj


def test_vocabularies_match_the_design():
    assert values(MigrationStatus) == {
        "unknown",
        "not_required",
        "not_started",
        "in_progress",
        "partial",
        "complete",
    }
    assert values(IntegrationStatus) == {
        "in_base",
        "not_applicable",
        "not_attempted",
        "clean",
        "conflict_generated_only",
        "conflict",
        "git_dependency_missing",
        "excluded",
        "stale",
        "unknown",
        "revision_pending",
    }
    assert values(ValidationStatus) == {
        "none",
        "loaded",
        "updated",
        "completed",
        "tested",
        "asserted",
        "failed",
        "stale",
        "no_evidence",
        "unknown",
    }
    assert values(DependencyReadiness) == {"ready", "waiting", "uncertain", "blocked"}
    assert values(Relation) == {"existing", "new", "renamed", "merged", "removed"}
    assert values(RelationOutcome) == {
        "L2",
        "L2n",
        "L2r",
        "L2m",
        "removed_ok",
        "removed_referenced",
        "unexpected_missing",
    }
    assert values(ScriptState) == {
        "executed",
        "invoked_incomplete",
        "not_invoked",
        "not_due",
        "unknown",
    }
    assert values(OverallStatus) == {
        "to_do",
        "in_progress",
        "partial",
        "done",
        "nothing_to_do",
        "blocked",
        "failed",
        "unknown",
    }
    assert CRITERIA == tuple(f"F{i}" for i in range(1, 11))


def test_snapshot_roundtrip_and_provenance(envelope):
    snap = roundtrip(
        Snapshot,
        {
            **envelope,
            "schema": "oulab/snapshot/v1",
            "observed_at": "2026-12-12T09:00:00+00:00",
            "sources": {"target": {"repo": "OCA/OpenUpgrade", "branch": "20.0", "tip_sha": "a" * 40}},
            "prs": [
                {
                    "number": 6133,
                    "head_sha": {"value": "e" * 40, "provenance": "observed"},
                    "state": {"provenance": "missing"},
                    "merged": {"value": False, "provenance": "inferred"},
                    "base_ref": {"provenance": "missing"},
                }
            ],
            "ci_claims": [{"pr": 6133, "head_sha": "e" * 40, "workflow": "test-migration"}],
            "completeness": {"complete": False, "github": {"authenticated": False}},
        },
    )
    assert snap.prs[0].state.value is None and snap.prs[0].state.provenance == "missing"
    assert snap.ci_claims[0].tests_executed is None  # unknown, never zero


def test_module_state_roundtrip_and_defaults(envelope):
    state = roundtrip(
        ModuleState,
        {
            **envelope,
            "schema": "oulab/module-state/v1",
            "module": "product",
            "universe": "existing",
            "migration": {"status": "in_progress"},
            "integration": {"status": "not_attempted"},
            "validation": {"status": "no_evidence", "observed_level": "L2"},
            "overall": {"status": "in_progress", "reason": "work only in an open PR"},
        },
    )
    assert state.validation.l3_provisional is True  # provisional until R5 (design 9.6)
    assert state.migration.handled_ratio == "unknown"
    assert state.dependency_readiness is DependencyReadiness.UNCERTAIN
    assert state.timestamps.left_censored is False


def test_unknown_fields_are_ignored_by_readers(envelope):
    payload = {
        **envelope,
        "schema": "oulab/migration-plan/v1",
        "future_field": {"added": "in a minor version"},
    }
    assert MigrationPlan.model_validate(payload).modes[0].value == "tip"


def test_schema_ids_are_fixed(envelope):
    with pytest.raises(ValidationError):
        MigrationPlan.model_validate({**envelope, "schema": "oulab/other/v1"})


def test_pr_edge_types_include_mentioned_but_reject_unknown():
    PrEdge.model_validate({"from": 1, "to": 2, "type": "mentioned"})
    with pytest.raises(ValidationError):
        PrEdge.model_validate({"from": 1, "to": 2, "type": "depends"})


def test_graph_roundtrip(envelope):
    roundtrip(
        DependencyGraph,
        {
            **envelope,
            "schema": "oulab/dependency-graph/v1",
            "module_graph": {
                "nodes": [{"id": "mail", "kind": "in_scope"}],
                "edges": [{"from": "mail", "to": "base", "resolved_to": "base", "status": "ready"}],
            },
            "pr_graph": {"nodes": [{"id": 6133, "head_sha": "e" * 40}], "edges": []},
        },
    )


def test_manifest_roundtrip_with_real_experiment_values(envelope):
    manifest = roundtrip(
        IntegrationManifest,
        {
            **envelope,
            "schema": "oulab/integration-manifest/v1",
            "mode": "anchor",
            "base": "b6b9c378c44f97b39b8a909719b6afed7dfb32cc",
            "merges": [
                {"pr": 6133, "sha": "e94f80d66622f574eab8a189939db48e84851b52"},
                {"pr": 6068, "sha": "9cc95d2d96e243d294c9c3d9608988f4afcc2356"},
            ],
            "status": "clean",
            "result": {
                "tree": "f5c813e24e8b2d6dd88ad4970b63ed4c0f35e990",
                "head": "e202c23d9963114d480ebf55597d87f987f5620b",
                "preflight_tree_equal": True,
            },
            "conflicts": [],
        },
    )
    assert manifest.result.tree.startswith("f5c813e2")


def test_conflict_uses_the_class_alias(envelope):
    manifest = IntegrationManifest.model_validate(
        {
            **envelope,
            "schema": "oulab/integration-manifest/v1",
            "mode": "tip",
            "base": "a" * 40,
            "status": "conflict_generated_only",
            "conflicts": [
                {
                    "step": 1,
                    "pr": 6068,
                    "path": "openupgrade_scripts/scripts/base/20.0.1.3/upgrade_analysis.txt",
                    "class": "generated",
                    "type": "add_add",
                }
            ],
        }
    )
    dumped = json.loads(manifest.model_dump_json(by_alias=True))
    assert dumped["conflicts"][0]["class"] == "generated"


@pytest.mark.parametrize("bad", ["valid_pass_ish", "invalid", "invalid:No Tests", "pass"])
def test_run_validity_pattern_rejects_malformed_values(envelope, bad):
    payload = {
        **envelope,
        "schema": "oulab/run-result/v1",
        "run_id": "r1",
        "kind": "final",
        "build": {"manifest_hash": "h", "tree": "t"},
        "scope": {"closed": True},
        "validity": bad,
        "process": {"exit_code": 0},
        "tests": {"executed": 0, "passed": 0, "failed": 0, "skipped": 0},
    }
    with pytest.raises(ValidationError):
        RunResult.model_validate(payload)


def test_zero_test_run_result_is_representable_as_invalid(envelope):
    run = roundtrip(
        RunResult,
        {
            **envelope,
            "schema": "oulab/run-result/v1",
            "run_id": "r1",
            "kind": "final",
            "build": {"manifest_hash": "h", "tree": "t"},
            "scope": {"closed": True, "external_declared": []},
            "validity": "invalid:no_test_evidence",
            "criteria": {"F4": "pass", "F7": "fail", "F8": "not_evaluated"},
            "process": {"exit_code": 0},
            "tests": {"executed": 0, "passed": 0, "failed": 0, "skipped": 0},
        },
    )
    assert run.process.exit_code == 0 and run.validity.startswith("invalid")


def test_metrics_bounds_and_counts(envelope):
    metrics = roundtrip(
        Metrics,
        {
            **envelope,
            "schema": "oulab/metrics/v1",
            "metric_definition_version": 1,
            "comparability_key": {"transition": "19.0-20.0", "mode": "tip", "universe_hash": "u"},
            "metrics": {
                "work_started": {
                    "bounds": [0.625, 0.75],
                    "counts": {"confirmed_positive": 10, "unknown_membership": 2},
                    "formula": "work_started/v1",
                }
            },
        },
    )
    assert metrics.metrics["work_started"].value is None  # no point value while unknowns exist


def test_history_and_emig_roundtrip(envelope):
    roundtrip(
        HistoryEntry,
        {
            **envelope,
            "schema": "oulab/history/v1",
            "run_id": "r1",
            "observed_at": "2026-12-12T09:00:00+00:00",
            "comparability_key": {"transition": "19.0-20.0", "mode": "tip", "universe_hash": "u"},
        },
    )
    report = roundtrip(
        EmigReport,
        {
            **envelope,
            "schema": "oulab/emig-report/v1",
            "build": {"manifest_hash": "h", "tree": "t"},
            "scopes": [{"id": "s1", "full_equivalence": {"B1": True, "B3": "inconclusive"}}],
            "decision": {"staged_allowed": False, "reason": "inconclusive"},
        },
    )
    assert report.digest.algorithm == "sha256"
    assert report.digest.canonical == "oulab-digest/v1"
