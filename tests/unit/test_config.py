from pathlib import Path

import pytest

from oulab.config import (
    ConfigError,
    ExternalPolicy,
    SecretToken,
    Transition,
    TransitionConfig,
    github_token,
    load_config,
)

EXAMPLE = Path(__file__).resolve().parents[2] / "config" / "transition.example.yml"


def test_example_config_loads_and_derives_names():
    cfg = load_config(EXAMPLE)
    assert cfg.coverage_path() == "docsource/modules190-200.rst"  # verified rule (V3)
    assert cfg.target_branch() == "20.0"
    assert cfg.previous_branch() == "19.0"
    assert cfg.tracker_title() == "Migration to version 20.0"


def test_next_transition_needs_no_code_change():
    cfg = TransitionConfig(transition={"from": "20.0", "to": "21.0"})
    assert cfg.coverage_path() == "docsource/modules200-210.rst"
    assert cfg.target_branch() == "21.0"


@pytest.mark.parametrize(
    "bad",
    [{"from": "19.0", "to": "21.0"}, {"from": "20.0", "to": "19.0"}, {"from": "x", "to": "y"}],
)
def test_invalid_transitions_are_rejected(bad):
    with pytest.raises(ValueError):
        Transition.model_validate(bad)


def test_adopted_defaults_are_applied():
    cfg = TransitionConfig(transition={"from": "19.0", "to": "20.0"})
    assert cfg.external_policy is ExternalPolicy.ASSUME_UNKNOWN
    assert cfg.external_declared == []
    assert cfg.stale_after_days == 14
    assert cfg.min_n == 3
    assert cfg.carry_forward is False
    assert cfg.pr_scope.min_number is None  # the tracker issue number is used instead


def test_generated_conflict_class_matches_verified_generated_files():
    cfg = TransitionConfig(transition={"from": "19.0", "to": "20.0"})
    assert set(cfg.conflict_classes["generated"]) == {
        "**/upgrade_analysis.txt",
        "**/noupdate_changes.xml",
    }


def test_missing_and_malformed_files(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "absent.yml")
    bad = tmp_path / "list.yml"
    bad.write_text("- a\n- b\n")
    with pytest.raises(ConfigError):
        load_config(bad)
    broken = tmp_path / "broken.yml"
    broken.write_text("a: [unclosed\n")
    with pytest.raises(ConfigError):
        load_config(broken)


def test_token_absent_means_anonymous_mode():
    assert github_token({}) is None
    assert github_token({"GITHUB_TOKEN": "   "}) is None


def test_token_is_read_from_the_environment_and_never_revealed_in_text():
    token = github_token({"GITHUB_TOKEN": "ghp_supersecret"})
    assert isinstance(token, SecretToken)
    assert token.reveal() == "ghp_supersecret"
    assert "supersecret" not in repr(token)
    assert "supersecret" not in str(token)
    assert "supersecret" not in f"{token!r} {token}"


def test_token_uses_process_environment_by_default(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "abc")
    assert github_token().reveal() == "abc"
    monkeypatch.delenv("GITHUB_TOKEN")
    assert github_token() is None
