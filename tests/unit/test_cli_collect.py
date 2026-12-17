import json
import subprocess

import pytest
from scenario import Router, build_world

from oulab import cli
from oulab.exitcodes import ExitCode
from oulab.sources.git import Git
from oulab.sources.github import GitHubClient

pytestmark = pytest.mark.git


@pytest.fixture
def env(tmp_path, monkeypatch):
    world = build_world(tmp_path / "w")
    config = tmp_path / "cfg.yml"
    config.write_text("transition: {from: '19.0', to: '20.0'}\n")
    state = {"router": Router(world)}
    monkeypatch.setattr(cli, "Git", lambda: Git(allow_file=True))
    monkeypatch.setattr(cli, "GitHubClient", lambda **kw: GitHubClient(transport=state["router"], **kw))
    monkeypatch.setattr("oulab.collect.github_url", world.remote_url)
    return {
        "world": world,
        "config": config,
        "work": tmp_path / "work",
        "out": tmp_path / "out",
        "state": state,
    }


def argv(env, *extra):
    return [
        "--config", str(env["config"]), "--workdir", str(env["work"]), "--out", str(env["out"]),
        *extra, "collect",
    ]  # fmt: skip


def test_collect_requires_config_workdir_and_out(capsys):
    assert cli.main(["collect"]) == int(ExitCode.USAGE_OR_CONFIG)
    assert "needs --config" in capsys.readouterr().err


def test_collect_refuses_offline(env, capsys):
    assert cli.main(argv(env, "--offline")) == int(ExitCode.USAGE_OR_CONFIG)
    assert "needs the network" in capsys.readouterr().err


def test_complete_collection_exits_zero_and_writes_the_snapshot(env, capsys):
    env["state"]["router"] = Router(env["world"])
    code = cli.main(argv(env, "--json", "--require-complete"))
    # the fake API serves the full scenario only for tracker/PR calls; coverage, tracker and
    # PRs are all available, so the snapshot must be complete
    summary = json.loads(capsys.readouterr().out)
    assert code == int(ExitCode.OK) and summary["complete"] is True
    assert (env["out"] / "19.0-20.0").exists()
    assert summary["prs_in_scope"] == 3 and summary["missing_fields"] == []


def test_partial_collection_warns_and_exits_zero_without_the_flag(env, capsys):
    env["state"]["router"] = Router(env["world"], exhausted=True)
    code = cli.main(argv(env))
    captured = capsys.readouterr()
    assert code == int(ExitCode.OK)
    assert "complete: False" in captured.out
    assert "unknown, not negative" in captured.err


def test_require_complete_turns_a_partial_snapshot_into_exit_code_2(env, capsys):
    env["state"]["router"] = Router(env["world"], exhausted=True)
    assert cli.main(argv(env, "--require-complete")) == int(ExitCode.INCOMPLETE_INPUT)
    # the Snapshot is still written: a partial result is never erased
    assert any((env["out"] / "19.0-20.0").iterdir())


def test_workdir_inside_a_repository_is_refused(env, tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    env["work"] = repo / "work"
    assert cli.main(argv(env)) == int(ExitCode.USAGE_OR_CONFIG)
    assert "inside the Git working tree" in capsys.readouterr().err


def test_missing_target_branch_is_a_clean_error(env, tmp_path, capsys):
    env["config"].write_text("transition: {from: '19.0', to: '20.0'}\nupstream: {target_branch: nope}\n")
    assert cli.main(argv(env)) == int(ExitCode.USAGE_OR_CONFIG)
    assert "not found" in capsys.readouterr().err
