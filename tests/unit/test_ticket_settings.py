# Unit tests for picking the board and running report_bugs (no browser, no real board)
import json

import pytest
import requests
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import scanner.tickets as tickets
from scanner.config import ScanConfig
from scanner.scan import ScanResult
from scanner.tickets import board_key, get_sender, load_settings, report_bugs
from scanner.tickets.file_sender import FileSender
from scanner.tickets.jira import JiraSender
from scanner.tickets.linear import LinearSender
from tests.unit.fake_http import FakeResponse, FakeSession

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


# ---------- Settings from .env ----------

def test_ada_tickets_in_dotenv_is_ignored(tmp_path):
    # Arrange: a .env that turns real tickets on, next to a normal board setting
    dotenv = tmp_path / ".env"
    dotenv.write_text("ADA_TICKETS=1\nJIRA_URL=https://team.atlassian.net\n")
    environ = {}

    # Act: a plain dict stands in for the real environment
    load_settings(dotenv, environ)

    # Assert: the board setting is read, ADA_TICKETS is not
    assert environ == {"JIRA_URL": "https://team.atlassian.net"}


def test_ada_tickets_set_for_the_run_still_counts(tmp_path):
    # ADA_TICKETS=1 pytest ... (or a CI variable) is the way to ask for real tickets
    dotenv = tmp_path / ".env"
    dotenv.write_text("ADA_TICKETS=0\n")
    environ = {"ADA_TICKETS": "1"}

    load_settings(dotenv, environ)

    assert environ == {"ADA_TICKETS": "1"}


def test_real_env_vars_win_over_dotenv(tmp_path):
    dotenv = tmp_path / ".env"
    dotenv.write_text("JIRA_PROJECT=FROM_FILE\n")
    environ = {"JIRA_PROJECT": "FROM_CI"}

    load_settings(dotenv, environ)

    assert environ == {"JIRA_PROJECT": "FROM_CI"}


def test_dotenv_names_without_a_value_are_skipped(tmp_path):
    # "JIRA_PROJECT" alone (no "=") has no value; "JIRA_EMAIL=" is an empty one
    dotenv = tmp_path / ".env"
    dotenv.write_text("JIRA_PROJECT\nJIRA_EMAIL=\n")
    environ = {}

    load_settings(dotenv, environ)

    assert environ == {"JIRA_EMAIL": ""}


def test_missing_dotenv_changes_nothing(tmp_path):
    environ = {"JIRA_URL": "https://team.atlassian.net"}

    load_settings(tmp_path / "no-such.env", environ)

    assert environ == {"JIRA_URL": "https://team.atlassian.net"}


# ---------- Screenshots must not stop the tickets ----------

class WorkingBoard:
    name = "Fake"
    def find_open(self, draft):
        return None
    def create(self, draft):
        return f"BUG-{draft.rule_id}"


@pytest.mark.parametrize("error", [
    PlaywrightTimeoutError("Timeout 30000ms exceeded"),
    OSError("screenshots folder can't be made"),
])
def test_failed_screenshots_still_file_the_tickets(tmp_path, monkeypatch, capsys, error):
    # Arrange: the whole screenshot step fails
    def broken_screenshots(page, violations, folder):
        raise error
    monkeypatch.setattr(tickets, "take_screenshots", broken_screenshots)
    result = make_result(tmp_path, [CRITICAL, SERIOUS])

    # Act: no error reaches the caller
    filed = report_bugs(page=None, result=result, board=WorkingBoard())

    # Assert: both tickets are filed (without pictures) and saved
    assert filed == [{"rule": "image-alt", "ticket": "BUG-image-alt", "new": True},
                     {"rule": "label", "ticket": "BUG-label", "new": True}]
    assert json.loads(result.report_path.read_text())["tickets"] == filed
    assert "filing tickets without them" in capsys.readouterr().out


# ---------- A null part in the board's answer (AttributeError) ----------

def test_null_part_of_an_answer_skips_only_that_ticket(tmp_path, monkeypatch, capsys):
    # Arrange: reading image-alt's answer calls .get() on None, label works
    monkeypatch.setattr(tickets, "take_screenshots", lambda page, violations, folder: {})

    class NullAnswerBoard(WorkingBoard):
        def create(self, draft):
            if draft.rule_id == "image-alt":
                raise AttributeError("'NoneType' object has no attribute 'get'")
            return "BUG-5"

    result = make_result(tmp_path, [CRITICAL, SERIOUS])

    # Act
    filed = report_bugs(page=None, result=result, board=NullAnswerBoard())

    # Assert: image-alt is skipped with a message, label is still filed
    assert filed == [{"rule": "label", "ticket": "BUG-5", "new": True}]
    assert "could not file a ticket for image-alt" in capsys.readouterr().out


def test_linear_answering_null_issue_create_does_not_stop_the_run(tmp_path, monkeypatch, capsys):
    # Arrange: the real Linear sender, with a fake HTTP session (nothing is sent).
    # Linear finds no open issue, then answers issueCreate: null without "errors"
    monkeypatch.setenv("LINEAR_API_KEY", "lin_key")
    monkeypatch.setenv("LINEAR_TEAM_ID", "team-1")
    monkeypatch.setattr(tickets, "take_screenshots", lambda page, violations, folder: {})
    session = FakeSession(FakeResponse({"data": {"issues": {"nodes": []}}}),
                          FakeResponse({"data": {"issueCreate": None}}))
    result = make_result(tmp_path, [CRITICAL])

    # Act
    filed = report_bugs(page=None, result=result, board=LinearSender(session))

    # Assert: the ticket is skipped and explained, and results.json is still saved
    assert filed == []
    assert "AttributeError" in capsys.readouterr().out
    assert json.loads(result.report_path.read_text())["tickets"] == []
