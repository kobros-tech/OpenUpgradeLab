from datetime import UTC, datetime

import pytest
import yaml
from scenario import Router, build_world

from oulab.collect import CollectError, collect, write_snapshot
from oulab.config import SecretToken, TransitionConfig
from oulab.export.atomic import MANIFEST_NAME
from oulab.model.snapshot import Snapshot
from oulab.sources.git import Git
from oulab.sources.github import GitHubClient

pytestmark = pytest.mark.git
NOW = datetime(2026, 12, 12, 9, 0, 0, tzinfo=UTC)
TOKEN = "ghp_fake_token_for_tests_only"


def cfg(**extra):
    return TransitionConfig.model_validate({"transition": {"from": "19.0", "to": "20.0"}, **extra})


def run(tmp_path, world, router, *, token=None, config=None, workdir=None):
    client = GitHubClient(token=token, transport=router)
    return collect(
        config or cfg(),
        git=Git(allow_file=True),
        github=client,
        workdir=workdir or tmp_path / "work",
        remote_url=world.remote_url,
        now=NOW,
    )


def test_full_api_snapshot_is_complete_and_pinned(tmp_path):
    world = build_world(tmp_path / "w")
    snap = run(tmp_path, world, Router(world), token=SecretToken(TOKEN))
    done = snap.completeness
    assert done.complete is True and done.missing_fields == []
    assert done.github.authenticated is True and done.github.quota_remaining is not None
    assert (done.pr_refs_total, done.prs_in_scope, done.prs_without_metadata) == (4, 3, 0)
    assert snap.sources.target.tip_sha == world.tip
    assert snap.sources.odoo_old.sha == world.odoo_old and snap.sources.odoo_new.sha == world.odoo_new
    assert snap.sources.coverage_file.blob and snap.sources.coverage_file.summary.rows > 0
    assert snap.sources.coverage_file.summary.status_counts == {
        "none": snap.sources.coverage_file.summary.existing
    }
    by = {p.number: p for p in snap.prs}
    assert sorted(by) == [101, 102, 103]  # PR 5 is below the scope threshold
    # every PR head from ls-remote is pinned, in scope or not (roadmap R1 acceptance)
    assert snap.pr_heads == {
        "5": snap.pr_heads["5"],
        "101": world.merged_head,
        "102": world.unmerged_head,
        "103": world.unmerged_head,
    }
    assert by[101].state.value == "open" and by[101].state.provenance == "observed"
    assert by[103].state.value == "closed" and by[103].merged.value is False
    assert snap.observed_at == NOW
    assert len(snap.snapshot_id) == 16


def test_ci_results_are_claims_with_unknown_test_counts(tmp_path):
    world = build_world(tmp_path / "w")
    snap = run(tmp_path, world, Router(world), token=SecretToken(TOKEN))
    assert {c.pr for c in snap.ci_claims} == {101, 102}  # tracker PRs only
    assert all(c.workflow == "test-migration" and c.conclusion == "success" for c in snap.ci_claims)
    assert all(c.tests_executed is None for c in snap.ci_claims)  # a green run proves nothing


def test_tracker_claims_are_recorded_as_claims(tmp_path):
    world = build_world(tmp_path / "w")
    snap = run(tmp_path, world, Router(world))
    assert {(c.module, c.pr) for c in snap.tracker_claims} == {("product", 101), ("mail", 102)}


def test_snapshot_id_is_deterministic_for_the_same_inputs(tmp_path):
    world = build_world(tmp_path / "w")
    first = run(tmp_path, world, Router(world))
    second = run(tmp_path, world, Router(world))  # reuses the mirror
    assert first.snapshot_id == second.snapshot_id


def test_exhausted_quota_degrades_to_missing_never_to_negative(tmp_path):
    world = build_world(tmp_path / "w")
    router = Router(world, exhausted=True)
    snap = run(tmp_path, world, router)
    done = snap.completeness
    assert done.complete is False
    assert {"pr.state", "pr.base_ref", "pr.merged", "ci_claims"} <= set(done.missing_fields)
    assert (done.prs_in_scope, done.prs_without_metadata) == (3, 3)
    assert len(snap.pr_heads) == done.pr_refs_total == 4  # heads need no API quota
    assert done.github.authenticated is False and done.github.quota_remaining == 0
    by = {p.number: p for p in snap.prs}
    for record in by.values():
        assert record.head_sha.provenance == "observed"  # Git needs no API quota (V12)
        assert record.state.value is None and record.state.provenance == "missing"
    assert by[101].merged.value is True and by[101].merged.provenance == "inferred"  # ancestry
    for number in (102, 103):  # no ancestry proves nothing: unknown, not False
        assert by[number].merged.value is None and by[number].merged.provenance == "missing"
    pulls = [u for u in router.calls if "/pulls/" in u]
    assert len(pulls) == 1  # stopped calling once the quota was exhausted


def test_missing_tracker_issue_is_reported_and_scope_falls_back(tmp_path):
    world = build_world(tmp_path / "w")
    snap = run(tmp_path, world, Router(world, no_search=True))
    assert "tracker_issue" in snap.completeness.missing_fields
    assert snap.prs == [] and snap.tracker_claims == []  # no tracker and no configured range
    scoped = run(
        tmp_path,
        world,
        Router(world, no_search=True),
        config=cfg(pr_scope={"min_number": 100}),
        workdir=tmp_path / "work2",
    )
    assert [p.number for p in scoped.prs] == [101, 102, 103]


def test_absent_target_branch_is_a_collection_error(tmp_path):
    world = build_world(tmp_path / "w")
    config = cfg(upstream={"target_branch": "nope"})
    with pytest.raises(CollectError):
        run(tmp_path, world, Router(world), config=config)


def test_missing_coverage_file_is_reported(tmp_path):
    world = build_world(tmp_path / "w", coverage=False)
    snap = run(tmp_path, world, Router(world))
    assert "coverage_file" in snap.completeness.missing_fields
    assert snap.sources.coverage_file.blob is None and snap.sources.coverage_file.summary is None


def test_write_snapshot_layout_manifest_and_roundtrip(tmp_path):
    world = build_world(tmp_path / "w")
    snap = run(tmp_path, world, Router(world))
    out = tmp_path / "out"
    directory = write_snapshot(out, snap)
    assert directory.parent == out / "19.0-20.0"
    assert directory.name.startswith("20261212T090000Z-")
    reloaded = Snapshot.model_validate(yaml.safe_load((directory / "snapshot.yml").read_text()))
    assert reloaded == snap
    manifest = (directory / MANIFEST_NAME).read_text()
    assert "snapshot.yml" in manifest and MANIFEST_NAME not in manifest
    assert not [p for p in directory.iterdir() if p.name.startswith(".")]  # no temp leftovers


def test_token_never_reaches_the_output(tmp_path):
    world = build_world(tmp_path / "w")
    client = GitHubClient(token=SecretToken(TOKEN), transport=Router(world))
    snap = collect(
        cfg(),
        git=Git(allow_file=True),
        github=client,
        workdir=tmp_path / "work",
        remote_url=world.remote_url,
        now=NOW,
    )
    directory = write_snapshot(tmp_path / "out", snap)
    for path in directory.iterdir():
        assert TOKEN not in path.read_text()
    assert TOKEN not in repr(snap) and TOKEN not in repr(client)


def test_tracker_pr_without_a_head_ref_is_missing_not_assumed(tmp_path):
    world = build_world(tmp_path / "w")
    router = Router(world)
    original = router.__call__

    def with_extra_tracker_line(url, headers):
        response = original(url, headers)
        if "/search/issues" in url:
            import json as _json

            body = _json.loads(response.body)
            body["items"][0]["body"] += "- [ ] sale - By @x - #777\n"
            response.body = _json.dumps(body).encode()
        return response

    snap = run(tmp_path, world, with_extra_tracker_line)
    by = {p.number: p for p in snap.prs}
    assert by[777].head_sha.value is None and by[777].head_sha.provenance == "missing"
    assert by[777].merged.value is None  # unknown, never False
