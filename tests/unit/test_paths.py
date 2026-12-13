import subprocess

import pytest

from oulab.paths import PathGuardError, assert_outside_git_worktree, containing_git_worktree


def test_plain_directory_is_allowed(tmp_path):
    assert assert_outside_git_worktree(tmp_path / "out") == (tmp_path / "out").resolve()


def test_directory_inside_a_repository_is_refused(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    nested = tmp_path / "a" / "b"
    assert containing_git_worktree(nested) == tmp_path.resolve()
    with pytest.raises(PathGuardError):
        assert_outside_git_worktree(nested, label="--out")
