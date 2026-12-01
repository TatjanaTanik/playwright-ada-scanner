# Unit tests for picking the board and running report_bugs (no browser, no real board)
import json

import pytest
import requests

import scanner.tickets as tickets
from scanner.config import ScanConfig
from scanner.scan import ScanResult
from scanner.tickets import board_key, get_sender, report_bugs
from scanner.tickets.file_sender import FileSender
from scanner.tickets.jira import JiraSender

JIRA_VARS = ["JIRA_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT"]


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    # Start every test with no ticket settings, whatever is in .env
    for name in ["ADA_TICKETS"] + JIRA_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    "written, key",
    [
        ("Jira", "jira"),
        ("Azure DevOps", "azure"),
        ("azure  boards", "azure"),
        ("LINEAR", "linear"),
        ("GitHub Issues", "github"),
        ("File", "file"),
    ],
)
def test_board_names_from_feature_files(written, key):
    assert board_key(written) == key


def test_unknown_board_lists_the_supported_ones():
    with pytest.raises(
        ValueError,
        match="Unknown board 'Trello'.*Jira, Azure DevOps, Linear, GitHub, File",
    ):
        board_key("Trello")


def test_without_ada_tickets_only_local_drafts():
    # The Background says Jira, but without ADA_TICKETS=1 nothing real is sent
    assert type(get_sender("Jira")) is FileSender


def test_with_ada_tickets_the_named_board_is_used(monkeypatch):
    monkeypatch.setenv("ADA_TICKETS", "1")
    for name in JIRA_VARS:
        monkeypatch.setenv(name, "x")
    assert type(get_sender("Jira")) is JiraSender


def test_missing_settings_are_named(monkeypatch):
    monkeypatch.setenv("ADA_TICKETS", "1")
    monkeypatch.setenv("JIRA_URL", "https://team.atlassian.net")
    with pytest.raises(ValueError, match="JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT"):
        get_sender("Jira")


def make_result(tmp_path, violations):
    return ScanResult(
        name="Home",
        url="https://example.com",
        target="page",
        config=ScanConfig(),
        violations=violations,
        report_path=tmp_path / "results.json",
    )


CRITICAL = {
    "id": "image-alt",
    "impact": "critical",
    "tags": ["wcag2a"],
    "nodes": [{"target": ["img"]}],
}
SERIOUS = {
    "id": "label",
    "impact": "serious",
    "tags": ["wcag2a"],
    "nodes": [{"target": ["input"]}],
}


def test_report_bugs_files_reuses_and_saves(tmp_path, monkeypatch):
    # Arrange: no real screenshots, and a board where "label" is already open
    monkeypatch.setattr(
        tickets, "take_screenshots", lambda page, violations, folder: {}
    )

    class FakeBoard:
        name = "Fake"

        def find_open(self, draft):
            return "BUG-1" if draft.rule_id == "label" else None

        def create(self, draft):
            return "BUG-2"

    monkeypatch.setattr(tickets, "get_sender", lambda board: FakeBoard())
    result = make_result(tmp_path, [CRITICAL, SERIOUS])

    # Act
    filed = report_bugs(page=None, result=result, board="Fake")

    # Assert: a new ticket for image-alt, the open one reused for label, both in results.json
    assert filed == [
        {"rule": "image-alt", "ticket": "BUG-2", "new": True},
        {"rule": "label", "ticket": "BUG-1", "new": False},
    ]
    assert result.tickets == filed
    assert json.loads(result.report_path.read_text())["tickets"] == filed


def test_board_down_does_not_stop_the_scan(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        tickets, "take_screenshots", lambda page, violations, folder: {}
    )

    class DownBoard:
        name = "Fake"

        def find_open(self, draft):
            raise requests.ConnectionError("board is down")

    monkeypatch.setattr(tickets, "get_sender", lambda board: DownBoard())

    filed = report_bugs(
        page=None, result=make_result(tmp_path, [CRITICAL]), board="Fake"
    )

    assert filed == []
    assert "could not file a ticket for image-alt" in capsys.readouterr().out


def test_unexpected_board_answer_does_not_stop_the_other_tickets(
    tmp_path, monkeypatch, capsys
):
    # Arrange: the board's answer for image-alt is missing a field (TypeError), label works
    monkeypatch.setattr(
        tickets, "take_screenshots", lambda page, violations, folder: {}
    )

    class OddBoard:
        name = "Fake"

        def find_open(self, draft):
            return None

        def create(self, draft):
            if draft.rule_id == "image-alt":
                # The error Python gives when reading a field from an empty (None) answer
                raise TypeError("'NoneType' object is not subscriptable")
            return "BUG-3"

    result = make_result(tmp_path, [CRITICAL, SERIOUS])

    # Act: a sender object is passed straight in, as the Gherkin step does
    filed = report_bugs(page=None, result=result, board=OddBoard())

    # Assert: image-alt is skipped with a message, label is still filed and saved
    assert filed == [{"rule": "label", "ticket": "BUG-3", "new": True}]
    assert "could not file a ticket for image-alt" in capsys.readouterr().out
    assert json.loads(result.report_path.read_text())["tickets"] == filed


def test_tickets_filed_before_a_crash_are_still_saved(tmp_path, monkeypatch):
    # Arrange: the first ticket is filed, then something we don't catch goes wrong
    monkeypatch.setattr(
        tickets, "take_screenshots", lambda page, violations, folder: {}
    )

    class CrashingBoard:
        name = "Fake"

        def find_open(self, draft):
            return None

        def create(self, draft):
            if draft.rule_id == "label":
                raise RuntimeError("unexpected")
            return "BUG-4"

    result = make_result(tmp_path, [CRITICAL, SERIOUS])

    # Act: the crash still reaches the test
    with pytest.raises(RuntimeError):
        report_bugs(page=None, result=result, board=CrashingBoard())

    # Assert: but the ticket filed before it is in results.json
    saved = json.loads(result.report_path.read_text())["tickets"]
    assert saved == [{"rule": "image-alt", "ticket": "BUG-4", "new": True}]


def test_nothing_blocking_files_nothing(tmp_path):
    assert report_bugs(page=None, result=make_result(tmp_path, []), board="Jira") == []
