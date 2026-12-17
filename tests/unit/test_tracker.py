from collections import defaultdict
from pathlib import Path

from oulab.sources.tracker import parse_tracker

BODY = (Path(__file__).resolve().parents[1] / "fixtures" / "tracker_issue_6044.md").read_text()
REPO = "OCA/OpenUpgrade"


def entries():
    return parse_tracker(BODY, REPO)


def test_modules_map_to_their_prs():
    by_label = {e.label: e for e in entries() if e.is_module and e.repo == REPO}
    assert by_label["base"].pr == 6068
    assert by_label["product"].pr == 6133
    assert by_label["bus"].pr == 6087 and by_label["web_tour"].pr == 6087


def test_one_pr_can_cover_several_modules():
    modules_by_pr = defaultdict(set)
    for e in entries():
        if e.is_module and e.repo == REPO:
            modules_by_pr[e.pr].add(e.label)
    assert modules_by_pr[6087] == {"bus", "mail", "web_tour"}


def test_urls_keep_their_own_repository_and_checkbox_state():
    by_pr = {e.pr: e for e in entries()}
    assert by_pr[3748].repo == "OCA/server-tools" and by_pr[3748].checked is True
    assert by_pr[6046].repo == REPO and by_pr[6046].checked is False  # merged upstream, still unchecked


def test_task_lines_are_not_modules():
    tasks = {e.label for e in entries() if not e.is_module}
    assert "update testdb cronjob to generate v19 testdb" in tasks
    assert "update analysis cronjob to generate v19-v20 analysis" in tasks


def test_a_pr_inside_a_url_is_not_counted_twice():
    numbers = [e.pr for e in entries() if e.pr == 6043]
    assert numbers == [6043]


def test_lines_without_checkbox_or_pr_are_ignored():
    body = "intro mentions #99\n- not a checkbox #5\n- [ ] orphan with no pr\n- [x] sale - #7\n"
    parsed = parse_tracker(body, REPO)
    assert [(e.label, e.pr, e.checked) for e in parsed] == [("sale", 7, True)]


def test_duplicates_collapse():
    body = "- [ ] base - #1 and also #1\n"
    assert len(parse_tracker(body, REPO)) == 1
