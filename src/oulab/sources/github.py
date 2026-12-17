"""GitHub REST adapter: optional token, quota tracking, ETag cache, explicit degradation.

Anonymous mode is a first-class mode (design 7.5). When the quota is exhausted the caller receives
RateLimited and records the affected fields as missing; it never reads absence as a negative.
The token is only ever placed in the Authorization header and never appears in messages or logs.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from oulab import __version__
from oulab.config import SecretToken

API = "https://api.github.com"


class GitHubError(RuntimeError):
    pass


class RateLimited(GitHubError):
    def __init__(self, reset: int | None = None) -> None:
        super().__init__("GitHub rate limit reached")
        self.reset = reset


class NotFound(GitHubError):
    pass


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


class Transport(Protocol):
    def __call__(self, url: str, headers: dict[str, str]) -> Response: ...


def urllib_transport(url: str, headers: dict[str, str]) -> Response:
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 (https only, fixed host)
    try:
        with urllib.request.urlopen(request, timeout=60) as resp:  # noqa: S310
            return Response(resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read())
    except urllib.error.HTTPError as exc:
        return Response(exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read())
    except urllib.error.URLError as exc:
        raise GitHubError(f"network error: {exc.reason}") from exc


@dataclass
class Quota:
    remaining: int | None = None
    reset: int | None = None


@dataclass
class PullInfo:
    number: int
    state: str
    merged: bool
    base_ref: str
    head_sha: str
    draft: bool


@dataclass
class RunInfo:
    workflow: str
    conclusion: str | None


@dataclass
class GitHubClient:
    token: SecretToken | None = None
    transport: Transport = urllib_transport
    cache_dir: Path | None = None
    max_wait_s: int = 0
    base: str = API
    quota: Quota = field(default_factory=Quota)

    @property
    def authenticated(self) -> bool:
        return self.token is not None

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"oulab/{__version__}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token is not None:
            headers["Authorization"] = f"Bearer {self.token.reveal()}"
        return headers

    def _cache_path(self, url: str) -> Path | None:
        if self.cache_dir is None:
            return None
        safe = urllib.parse.quote(url, safe="")[:180]
        return self.cache_dir / f"{safe}.json"

    def get_json(self, path: str, params: dict[str, str] | None = None) -> Any:
        url = self.base + path + (f"?{urllib.parse.urlencode(params)}" if params else "")
        headers = self._headers()
        cached: dict[str, Any] | None = None
        cache_file = self._cache_path(url)
        if cache_file is not None and cache_file.exists():
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            headers["If-None-Match"] = cached["etag"]
        for attempt in (0, 1):
            response = self.transport(url, headers)
            self._update_quota(response)
            if response.status == 304 and cached is not None:
                return cached["body"]
            if response.status == 404:
                raise NotFound(path)
            if response.status in (403, 429):
                retry_after = response.headers.get("retry-after")
                exhausted = response.headers.get("x-ratelimit-remaining") == "0"
                if retry_after and attempt == 0 and int(retry_after) <= self.max_wait_s:
                    time.sleep(int(retry_after))
                    continue
                if exhausted or retry_after or response.status == 429:
                    raise RateLimited(self.quota.reset)
                raise GitHubError(f"HTTP {response.status} for {path}")
            if response.status >= 400:
                raise GitHubError(f"HTTP {response.status} for {path}")
            body = json.loads(response.body.decode("utf-8"))
            etag = response.headers.get("etag")
            if cache_file is not None and etag:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(json.dumps({"etag": etag, "body": body}), encoding="utf-8")
            return body
        raise RateLimited(self.quota.reset)  # pragma: no cover

    def _update_quota(self, response: Response) -> None:
        remaining = response.headers.get("x-ratelimit-remaining")
        reset = response.headers.get("x-ratelimit-reset")
        if remaining is not None and remaining.lstrip("-").isdigit():
            self.quota.remaining = int(remaining)
        if reset is not None and reset.isdigit():
            self.quota.reset = int(reset)

    def find_tracker_issue(self, repo: str, title: str) -> tuple[int, str] | None:
        query = f'repo:{repo} is:issue "{title}" in:title'
        data = self.get_json("/search/issues", {"q": query, "per_page": "5"})
        for item in data.get("items", []):
            if item.get("title", "").strip() == title:
                return int(item["number"]), item.get("body") or ""
        return None

    def pull(self, repo: str, number: int) -> PullInfo:
        data = self.get_json(f"/repos/{repo}/pulls/{number}")
        return PullInfo(
            number=number,
            state=str(data["state"]),
            merged=bool(data.get("merged", False)),
            base_ref=str(data["base"]["ref"]),
            head_sha=str(data["head"]["sha"]),
            draft=bool(data.get("draft", False)),
        )

    def workflow_runs(self, repo: str, head_sha: str) -> list[RunInfo]:
        data = self.get_json(f"/repos/{repo}/actions/runs", {"head_sha": head_sha, "per_page": "20"})
        return [
            RunInfo(workflow=str(run.get("name")), conclusion=run.get("conclusion"))
            for run in data.get("workflow_runs", [])
        ]
