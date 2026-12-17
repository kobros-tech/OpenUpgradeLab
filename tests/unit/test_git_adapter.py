import pytest
from helpers import commit_file, git, init_repo

from oulab.sources.git import Git, GitError

pytestmark = pytest.mark.git


@pytest.fixture
def remote(tmp_path):
    repo = init_repo(tmp_path / "upstream")
    base = commit_file(repo, "docsource/cov.rst", "a\n", "base")
    git(repo, "branch", "20.0")
    git(repo, "checkout", "-q", "20.0")
    tip = commit_file(repo, "docsource/cov.rst", "a\nb\n", "tip")
    git(repo, "update-ref", "refs/pull/7/head", base)  # an ancestor of the tip
    git(repo, "checkout", "-q", "-b", "side", base)
    side = commit_file(repo, "other.txt", "x\n", "side work")
    git(repo, "update-ref", "refs/pull/8/head", side)  # not an ancestor
    git(repo, "checkout", "-q", "20.0")
    return {"path": str(repo), "base": base, "tip": tip, "side": side}


def test_hardened_defaults_refuse_the_file_protocol(remote):
    with pytest.raises(GitError):
        Git().ls_remote(remote["path"])


def test_environment_is_hardened():
    env = Git()._env()
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_CONFIG_GLOBAL"] == "/dev/null"


def test_ls_remote_returns_refs_without_cloning(remote):
    refs = Git(allow_file=True).ls_remote(remote["path"], "refs/heads/20.0", "refs/pull/*/head")
    assert refs["refs/heads/20.0"] == remote["tip"]
    assert refs["refs/pull/7/head"] == remote["base"]
    assert refs["refs/pull/8/head"] == remote["side"]


def test_mirror_reads_blobs_at_a_pinned_sha(remote, tmp_path):
    g = Git(allow_file=True)
    mirror = g.ensure_mirror(remote["path"], tmp_path / "mirror", "20.0")
    assert g.show(mirror, remote["tip"], "docsource/cov.rst") == b"a\nb\n"
    assert g.show(mirror, remote["base"], "docsource/cov.rst") == b"a\n"
    assert g.blob_oid(mirror, remote["tip"], "docsource/cov.rst")
    assert g.blob_oid(mirror, remote["tip"], "absent.txt") is None
    assert g.show(mirror, remote["tip"], "absent.txt") is None


def test_mirror_is_reused_and_updated(remote, tmp_path):
    g = Git(allow_file=True)
    dest = tmp_path / "mirror"
    g.ensure_mirror(remote["path"], dest, "20.0")
    again = g.ensure_mirror(remote["path"], dest, "20.0")
    assert again == dest


def test_ancestry_is_true_false_or_unknown(remote, tmp_path):
    g = Git(allow_file=True)
    mirror = g.ensure_mirror(remote["path"], tmp_path / "mirror", "20.0")
    assert g.is_ancestor(mirror, remote["base"], remote["tip"]) is True
    assert g.fetch_ref(mirror, "refs/pull/8/head")
    assert g.is_ancestor(mirror, remote["side"], remote["tip"]) is False
    assert g.is_ancestor(mirror, "0" * 40, remote["tip"]) is None  # object missing: unknown


def test_fetching_an_absent_ref_reports_failure_without_raising(remote, tmp_path):
    g = Git(allow_file=True)
    mirror = g.ensure_mirror(remote["path"], tmp_path / "mirror", "20.0")
    assert g.fetch_ref(mirror, "refs/pull/999/head") is False
