"""Parse the tracker issue body (verified format V6): checklist lines naming modules and PRs.

Each PR reference on a line becomes one claim, so a PR that covers several modules and a module
that lists several PRs are both representable (many-to-many). Claims are never evidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CHECKBOX = re.compile(r"^\s*[-*]\s*\[(?P<mark>[ xX])\]\s*(?P<body>.*)$")
PR_URL = re.compile(r"https?://github\.com/(?P<repo>[\w.-]+/[\w.-]+)/pull/(?P<n>\d+)")
PR_REF = re.compile(r"(?<![\w/])#(?P<n>\d+)")
MODULE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class TrackerEntry:
    label: str
    pr: int
    repo: str  # the repository the PR belongs to
    checked: bool
    is_module: bool


def _label(body: str) -> str:
    cut = len(body)
    for sep in (" - ", ":"):
        index = body.find(sep)
        if index != -1:
            cut = min(cut, index)
    return body[:cut].strip()


def parse_tracker(body: str, default_repo: str) -> list[TrackerEntry]:
    entries: list[TrackerEntry] = []
    seen: set[tuple[str, int, str]] = set()
    for line in body.splitlines():
        match = CHECKBOX.match(line)
        if not match:
            continue
        text = match.group("body")
        stripped = PR_URL.sub("", text)
        label = _label(PR_REF.sub("", stripped))
        refs = [(m.group("repo"), int(m.group("n"))) for m in PR_URL.finditer(text)]
        refs += [(default_repo, int(m.group("n"))) for m in PR_REF.finditer(stripped)]
        for repo, number in refs:
            key = (label, number, repo)
            if key in seen:
                continue
            seen.add(key)
            entries.append(
                TrackerEntry(
                    label=label,
                    pr=number,
                    repo=repo,
                    checked=match.group("mark").lower() == "x",
                    is_module=bool(MODULE_NAME.match(label)),
                )
            )
    return entries
