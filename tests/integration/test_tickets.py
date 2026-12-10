# Integration test: report_bugs on the real W3C demo page, local "File" board (no real tickets)
from scanner.scan import scan
from scanner.tickets import report_bugs

from tests.integration.w3c_pages import *


def test_report_bugs_writes_one_draft_per_rule_and_no_repeats(
    page, tmp_path, monkeypatch
):
    # Arrange: reports/ in a temp folder, and never real tickets
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ADA_TICKETS", raising=False)
    page.goto(BAD_DEMO_PAGE)
    result = scan(page, "W3C bad demo home")

    # Act: file tickets twice
    first = report_bugs(page, result, "File")
    second = report_bugs(page, result, "File")

    # Assert: one Markdown draft per blocking rule
    drafts = sorted(
        p.stem
        for p in (tmp_path / "reports" / "W3C_bad_demo_home" / "tickets").glob("*.md")
    )
    assert drafts == sorted(v["id"] for v in result.blocking)
    assert all(ticket["new"] for ticket in first)
    # The second run finds them all already open
    assert [t["ticket"] for t in second] == [t["ticket"] for t in first]
    assert not any(ticket["new"] for ticket in second)
