import os
from pathlib import Path

import pytest

from oulab.sources.coverage_rst import CoverageRow, parse_coverage, summarize

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "coverage_excerpt.rst"


def rows():
    return parse_coverage(FIXTURE.read_text())


def test_header_separators_and_title_are_skipped():
    names = [r.name for r in rows()]
    assert "Module" not in names
    assert all(not n.startswith(("+", "=", "-")) for n in names)
    assert names[0] == "account"


def test_del_and_new_markers_are_flags_not_part_of_the_name():
    by_name = {r.name: r for r in rows()}
    assert by_name["account_add_gln"].flag == "del"
    assert by_name["account_add_gln"].extra == "Merged into account."
    assert by_name["account_payment_custom"].flag == "new"
    assert by_name["account"].flag == "existing"
    assert not any("|" in r.name for r in rows())


def test_extra_information_is_kept_verbatim():
    by_name = {r.name: r for r in rows()}
    assert by_name["account_check_printing"].extra == "No DB layout changes."


@pytest.mark.parametrize(
    ("status", "claim"),
    [
        ("", "none"),
        ("Nothing to do", "nothing_to_do"),
        ("Done", "done"),
        ("Done (partially)", "done"),
        ("Partial", "other:Partial"),
    ],
)
def test_status_is_normalized_to_a_claim(status, claim):
    assert CoverageRow("m", status, "", "existing").claim == claim


def test_summary_counts_flags_and_claims():
    summary = summarize(rows())
    assert summary["rows"] == len(rows())
    assert summary["existing"] + summary["new"] + summary["deleted"] == summary["rows"]
    assert summary["new"] == 3 and summary["deleted"] == 4
    assert summary["status_counts"] == {"none": summary["existing"]}


def test_text_without_a_table_gives_no_rows():
    assert parse_coverage("Title\n=====\n\nno table here\n") == []


@pytest.mark.e2e
@pytest.mark.skipif(not os.environ.get("OULAB_OU20"), reason="set OULAB_OU20 to an OpenUpgrade 20.0 checkout")
def test_real_20_0_file_matches_the_verified_counts():
    text = (Path(os.environ["OULAB_OU20"]) / "docsource" / "modules190-200.rst").read_text()
    summary = summarize(parse_coverage(text))
    assert (summary["rows"], summary["existing"], summary["new"], summary["deleted"]) == (681, 577, 54, 50)
    assert summary["status_counts"] == {"none": 577}  # every status is empty on 20.0 (V3)
