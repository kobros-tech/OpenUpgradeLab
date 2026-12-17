import pytest
from helpers import json_response

from oulab.config import SecretToken
from oulab.sources.github import GitHubClient, GitHubError, NotFound, RateLimited, Response

TOKEN = "ghp_fake_token_for_tests_only"


class Fake:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers):
        self.calls.append((url, dict(headers)))
        return self.responses.pop(0)


def test_anonymous_requests_carry_no_authorization_header():
    fake = Fake(json_response({"a": 1}))
    client = GitHubClient(transport=fake)
    assert client.get_json("/x") == {"a": 1}
    assert "Authorization" not in fake.calls[0][1]
    assert client.authenticated is False


def test_token_is_sent_but_never_shown():
    fake = Fake(json_response({}))
    client = GitHubClient(token=SecretToken(TOKEN), transport=fake)
    client.get_json("/x")
    assert fake.calls[0][1]["Authorization"] == f"Bearer {TOKEN}"
    assert client.authenticated is True
    assert TOKEN not in repr(client) and TOKEN not in str(client)


def test_quota_is_tracked_from_headers():
    fake = Fake(json_response({}, x_ratelimit_remaining="41", x_ratelimit_reset="1790000000"))
    client = GitHubClient(transport=fake)
    client.get_json("/x")
    assert client.quota.remaining == 41 and client.quota.reset == 1790000000


def test_not_found_and_other_errors():
    client = GitHubClient(transport=Fake(json_response({}, 404), json_response({}, 500)))
    with pytest.raises(NotFound):
        client.get_json("/missing")
    with pytest.raises(GitHubError):
        client.get_json("/boom")


def test_exhausted_quota_raises_rate_limited_and_records_zero():
    fake = Fake(json_response({}, 403, x_ratelimit_remaining="0", x_ratelimit_reset="1790000999"))
    client = GitHubClient(transport=fake)
    with pytest.raises(RateLimited) as caught:
        client.get_json("/x")
    assert caught.value.reset == 1790000999
    assert client.quota.remaining == 0


def test_a_plain_403_is_an_error_not_a_rate_limit():
    client = GitHubClient(transport=Fake(json_response({}, 403, x_ratelimit_remaining="12")))
    with pytest.raises(GitHubError) as caught:
        client.get_json("/forbidden")
    assert not isinstance(caught.value, RateLimited)


def test_retry_after_longer_than_the_allowed_wait_gives_up():
    fake = Fake(json_response({}, 403, retry_after="30"))
    with pytest.raises(RateLimited):
        GitHubClient(transport=fake, max_wait_s=0).get_json("/x")
    assert len(fake.calls) == 1


def test_short_retry_after_waits_once_and_retries(monkeypatch):
    slept = []
    monkeypatch.setattr("oulab.sources.github.time.sleep", slept.append)
    fake = Fake(json_response({}, 403, retry_after="2"), json_response({"ok": True}))
    assert GitHubClient(transport=fake, max_wait_s=5).get_json("/x") == {"ok": True}
    assert slept == [2]


def test_etag_cache_sends_if_none_match_and_serves_304(tmp_path):
    first = json_response({"v": 1}, etag='"abc"')
    second = Response(304, {}, b"")
    fake = Fake(first, second)
    client = GitHubClient(transport=fake, cache_dir=tmp_path)
    assert client.get_json("/x") == {"v": 1}
    assert client.get_json("/x") == {"v": 1}
    assert fake.calls[1][1]["If-None-Match"] == '"abc"'
    assert not any(TOKEN in p.read_text() for p in tmp_path.iterdir())


def test_find_tracker_issue_requires_the_exact_title():
    items = {
        "items": [
            {"number": 1, "title": "Migration to version 20.0 follow-up", "body": "no"},
            {"number": 6044, "title": "Migration to version 20.0", "body": "- [ ] base - #6068"},
        ]
    }
    client = GitHubClient(transport=Fake(json_response(items)))
    assert client.find_tracker_issue("OCA/OpenUpgrade", "Migration to version 20.0") == (
        6044,
        "- [ ] base - #6068",
    )
    empty = GitHubClient(transport=Fake(json_response({"items": []})))
    assert empty.find_tracker_issue("OCA/OpenUpgrade", "Migration to version 20.0") is None


def test_pull_and_workflow_runs_are_reduced_to_the_fields_used():
    pull = {
        "state": "open",
        "merged": False,
        "draft": True,
        "base": {"ref": "20.0"},
        "head": {"sha": "e" * 40},
    }
    runs = {"workflow_runs": [{"name": "test-migration", "conclusion": "success", "id": 1}]}
    client = GitHubClient(transport=Fake(json_response(pull), json_response(runs)))
    info = client.pull("OCA/OpenUpgrade", 6133)
    assert (info.state, info.merged, info.base_ref, info.draft) == ("open", False, "20.0", True)
    run = client.workflow_runs("OCA/OpenUpgrade", "e" * 40)[0]
    assert (run.workflow, run.conclusion) == ("test-migration", "success")
