"""A small fake world: local upstream and Odoo repositories plus a fake GitHub API."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from helpers import commit_file, git, init_repo, json_response

from oulab.sources.github import Response

COVERAGE = (Path(__file__).parent / "fixtures" / "coverage_excerpt.rst").read_text()
TRACKER_TITLE = "Migration to version 20.0"
TRACKER_BODY = "- [ ] product - By @x - #101\n- [ ] mail - By @x - #102\n"


@dataclass
class World:
    root: Path
    tip: str
    merged_head: str  # PR 101: an ancestor of the tip
    unmerged_head: str  # PR 102 and 103: not an ancestor
    odoo_old: str
    odoo_new: str

    def remote_url(self, repo: str) -> str:
        return str(self.root / repo.replace("/", "__"))


def build_world(root: Path, *, coverage: bool = True) -> World:
    up = init_repo(root / "OCA__OpenUpgrade")
    base = commit_file(up, "README.md", "x\n", "initial")
    git(up, "branch", "19.0")
    git(up, "checkout", "-q", "-b", "20.0")
    if coverage:
        commit_file(up, "docsource/modules190-200.rst", COVERAGE, "coverage file")
    merged = commit_file(up, "scripts/a.txt", "a\n", "merged work")
    tip = commit_file(up, "scripts/b.txt", "b\n", "tip")
    git(up, "checkout", "-q", "-b", "side", base)
    unmerged = commit_file(up, "scripts/c.txt", "c\n", "unmerged work")
    git(up, "checkout", "-q", "20.0")
    git(up, "update-ref", "refs/pull/101/head", merged)
    git(up, "update-ref", "refs/pull/102/head", unmerged)
    git(up, "update-ref", "refs/pull/103/head", unmerged)
    git(up, "update-ref", "refs/pull/5/head", base)  # below the scope threshold

    odoo = init_repo(root / "odoo__odoo")
    o1 = commit_file(odoo, "README", "1\n", "old")
    git(odoo, "branch", "19.0")
    git(odoo, "checkout", "-q", "-b", "20.0")
    o2 = commit_file(odoo, "README", "2\n", "new")
    return World(root, tip, merged, unmerged, o1, o2)


PULLS = {
    101: {"state": "open", "merged": False, "draft": False, "base": {"ref": "20.0"}},
    102: {"state": "open", "merged": False, "draft": True, "base": {"ref": "20.0"}},
    103: {"state": "closed", "merged": False, "draft": False, "base": {"ref": "20.0"}},
}


class Router:
    """Fake GitHub transport. Modes: ok, exhausted (core API), no_search."""

    def __init__(self, world: World, *, exhausted: bool = False, no_search: bool = False):
        self.world, self.exhausted, self.no_search = world, exhausted, no_search
        self.calls: list[str] = []

    def __call__(self, url: str, headers: dict[str, str]) -> Response:
        self.calls.append(url)
        limited = json_response({}, 403, x_ratelimit_remaining="0", x_ratelimit_reset="1790000000")
        if "/search/issues" in url:
            if self.no_search:
                return limited
            return json_response(
                {"items": [{"number": 100, "title": TRACKER_TITLE, "body": TRACKER_BODY}]},
                x_ratelimit_remaining="9",
            )
        if self.exhausted:
            return limited
        for number, data in PULLS.items():
            if url.endswith(f"/pulls/{number}"):
                head = {"sha": self.world.merged_head if number == 101 else self.world.unmerged_head}
                return json_response({**data, "head": head}, x_ratelimit_remaining="4000")
        if "/actions/runs" in url:
            return json_response(
                {"workflow_runs": [{"name": "test-migration", "conclusion": "success"}]},
                x_ratelimit_remaining="3999",
            )
        return json_response({}, 404)
