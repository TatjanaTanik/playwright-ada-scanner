# Unit tests for each board's sender: fake HTTP, so no real board is called
import pytest
import requests

from scanner.tickets.azure import AzureSender
from scanner.tickets.draft import TicketDraft
from scanner.tickets.github import GitHubSender
from scanner.tickets.jira import JiraSender
from scanner.tickets.linear import LinearSender
from tests.unit.fake_http import FakeResponse, FakeSession

TITLE = "[ADA] image-alt: Home"


@pytest.fixture
def draft(tmp_path):
    screenshot = tmp_path / "image-alt_1.png"
    screenshot.write_bytes(b"png")
    return TicketDraft(
        scan_name="Home",
        rule_id="image-alt",
        title=TITLE,
        description="Images need alt text",
        priority="Critical",
        labels=["ada-scan", "accessibility", "image-alt"],
        screenshots=[screenshot],
    )


# ---------- Jira ----------


@pytest.fixture
def jira_settings(monkeypatch):
    monkeypatch.setenv("JIRA_URL", "https://team.atlassian.net/")
    monkeypatch.setenv("JIRA_EMAIL", "qa@example.com")
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    monkeypatch.setenv("JIRA_PROJECT", "ADA")


def test_jira_finds_open_ticket_by_exact_title(jira_settings, draft):
    # Search returns a look-alike and the real one; only the exact title counts
    session = FakeSession(
        FakeResponse(
            {
                "issues": [
                    {
                        "key": "ADA-1",
                        "fields": {"summary": "[ADA] image-alt: Home page"},
                    },
                    {"key": "ADA-2", "fields": {"summary": TITLE}},
                ]
            }
        )
    )

    assert (
        JiraSender(session).find_open(draft)
        == "https://team.atlassian.net/browse/ADA-2"
    )
    method, url, kwargs = session.calls[0]
    assert url == "https://team.atlassian.net/rest/api/3/search/jql"
    assert 'labels = "image-alt"' in kwargs["params"]["jql"]
    assert "statusCategory != Done" in kwargs["params"]["jql"]


def test_jira_creates_bug_and_attaches_screenshot(jira_settings, draft):
    session = FakeSession(FakeResponse({"key": "ADA-7"}), FakeResponse([{}]))

    link = JiraSender(session).create(draft)

    assert link == "https://team.atlassian.net/browse/ADA-7"
    assert session.auth == ("qa@example.com", "token")
    fields = session.calls[0][2]["json"]["fields"]
    assert fields["project"] == {"key": "ADA"}
    assert fields["issuetype"] == {"name": "Bug"}
    assert fields["summary"] == TITLE
    assert fields["priority"] == {"name": "Highest"}
    # Second call: the screenshot upload
    assert session.calls[1][1].endswith("/rest/api/2/issue/ADA-7/attachments")


def test_jira_failed_upload_still_returns_the_ticket(jira_settings, draft, capsys):
    # Arrange: the issue is created, then the screenshot upload is refused (413: too large)
    session = FakeSession(FakeResponse({"key": "ADA-8"}), FakeResponse(status=413))

    # Act
    link = JiraSender(session).create(draft)

    # Assert: the ticket is not lost, and the failed upload is reported
    assert link == "https://team.atlassian.net/browse/ADA-8"
    assert (
        "ADA-8 was created, but image-alt_1.png could not be attached"
        in capsys.readouterr().out
    )


def test_jira_missing_screenshot_file_still_returns_the_ticket(
    jira_settings, draft, capsys
):
    # The screenshot was deleted before upload: open() fails, the ticket stays
    draft.screenshots[0].unlink()
    session = FakeSession(FakeResponse({"key": "ADA-9"}))

    assert (
        JiraSender(session).create(draft) == "https://team.atlassian.net/browse/ADA-9"
    )
    assert "could not be attached" in capsys.readouterr().out


# ---------- Azure DevOps ----------


@pytest.fixture
def azure_settings(monkeypatch):
    monkeypatch.setenv("AZURE_ORG", "team")
    monkeypatch.setenv("AZURE_PROJECT", "Web")
    monkeypatch.setenv("AZURE_PAT", "pat")


def test_azure_finds_open_bug(azure_settings, draft):
    session = FakeSession(FakeResponse({"workItems": [{"id": 42}]}))

    assert (
        AzureSender(session).find_open(draft)
        == "https://dev.azure.com/team/Web/_workitems/edit/42"
    )
    query = session.calls[0][2]["json"]["query"]
    assert f"[System.Title] = '{TITLE}'" in query
    assert "NOT IN ('Closed', 'Done', 'Removed', 'Resolved')" in query


def test_azure_no_open_bug(azure_settings, draft):
    session = FakeSession(FakeResponse({"workItems": []}))
    assert AzureSender(session).find_open(draft) is None


def test_azure_uploads_screenshot_then_creates_bug(azure_settings, draft):
    session = FakeSession(
        FakeResponse({"url": "https://attachment/1"}), FakeResponse({"id": 43})
    )

    link = AzureSender(session).create(draft)

    assert link == "https://dev.azure.com/team/Web/_workitems/edit/43"
    assert session.calls[0][1].endswith("/_apis/wit/attachments")
    method, url, kwargs = session.calls[1]
    assert url.endswith("/_apis/wit/workitems/$Bug")
    operations = {op["path"]: op["value"] for op in kwargs["json"]}
    assert operations["/fields/System.Title"] == TITLE
    assert operations["/fields/Microsoft.VSTS.Common.Priority"] == 1
    assert operations["/relations/-"] == {
        "rel": "AttachedFile",
        "url": "https://attachment/1",
    }


# ---------- Linear ----------


@pytest.fixture
def linear_settings(monkeypatch):
    monkeypatch.setenv("LINEAR_API_KEY", "lin_key")
    monkeypatch.setenv("LINEAR_TEAM_ID", "team-1")


def test_linear_finds_open_issue(linear_settings, draft):
    session = FakeSession(
        FakeResponse(
            {"data": {"issues": {"nodes": [{"url": "https://linear.app/x/WEB-3"}]}}}
        )
    )

    assert LinearSender(session).find_open(draft) == "https://linear.app/x/WEB-3"
    assert session.calls[0][2]["json"]["variables"] == {
        "team": "team-1",
        "title": TITLE,
    }


def test_linear_creates_issue(linear_settings, draft):
    session = FakeSession(
        FakeResponse(
            {
                "data": {
                    "issueCreate": {
                        "success": True,
                        "issue": {
                            "identifier": "WEB-4",
                            "url": "https://linear.app/x/WEB-4",
                        },
                    }
                }
            }
        )
    )

    assert LinearSender(session).create(draft) == "https://linear.app/x/WEB-4"
    assert session.headers["Authorization"] == "lin_key"
    issue_input = session.calls[0][2]["json"]["variables"]["input"]
    assert issue_input["teamId"] == "team-1"
    assert issue_input["priority"] == 1


def test_linear_not_created_is_a_clear_error(linear_settings, draft):
    # Linear answers success: false and no issue: a clear error, not a TypeError
    session = FakeSession(
        FakeResponse({"data": {"issueCreate": {"success": False, "issue": None}}})
    )

    with pytest.raises(requests.HTTPError, match="issue for image-alt was not created"):
        LinearSender(session).create(draft)


def test_linear_graphql_error_is_raised(linear_settings, draft):
    # Linear answers 200 with "errors": that must still count as a failure
    session = FakeSession(FakeResponse({"errors": [{"message": "Bad team"}]}))

    with pytest.raises(Exception, match="Bad team"):
        LinearSender(session).find_open(draft)


# ---------- GitHub ----------


@pytest.fixture
def github_settings(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_x")
    monkeypatch.setenv("GITHUB_REPO", "team/web")


def test_github_finds_open_issue_by_exact_title(github_settings, draft):
    session = FakeSession(
        FakeResponse(
            [
                {
                    "title": "[ADA] image-alt: Home page",
                    "html_url": "https://github.com/team/web/issues/1",
                },
                {"title": TITLE, "html_url": "https://github.com/team/web/issues/2"},
            ]
        )
    )

    assert (
        GitHubSender(session).find_open(draft) == "https://github.com/team/web/issues/2"
    )
    method, url, kwargs = session.calls[0]
    # The issue list (always up to date), not Search (which lags behind)
    assert url == "https://api.github.com/repos/team/web/issues"
    assert kwargs["params"]["state"] == "open"
    assert kwargs["params"]["labels"] == "ada-scan,image-alt"


def test_github_reads_every_page(github_settings, draft, monkeypatch):
    # Arrange: 2 issues per page, and our issue is on page 2
    monkeypatch.setattr("scanner.tickets.github.PER_PAGE", 2)
    other = {
        "title": "[ADA] image-alt: Cart",
        "html_url": "https://github.com/team/web/issues/1",
    }
    session = FakeSession(
        FakeResponse([other, other]),
        FakeResponse(
            [{"title": TITLE, "html_url": "https://github.com/team/web/issues/9"}]
        ),
    )

    # Act + Assert
    assert (
        GitHubSender(session).find_open(draft) == "https://github.com/team/web/issues/9"
    )
    assert [call[2]["params"]["page"] for call in session.calls] == [1, 2]


def test_github_no_open_issue_stops_after_last_page(github_settings, draft):
    # One page that isn't full: nothing more to read
    session = FakeSession(FakeResponse([]))
    assert GitHubSender(session).find_open(draft) is None
    assert len(session.calls) == 1


def test_github_skips_pull_requests_with_the_same_title(github_settings, draft):
    session = FakeSession(
        FakeResponse(
            [
                {
                    "title": TITLE,
                    "html_url": "https://github.com/team/web/pull/5",
                    "pull_request": {},
                },
            ]
        )
    )
    assert GitHubSender(session).find_open(draft) is None


def test_github_creates_issue_with_priority_label(github_settings, draft):
    session = FakeSession(
        FakeResponse({"html_url": "https://github.com/team/web/issues/3"})
    )

    assert GitHubSender(session).create(draft) == "https://github.com/team/web/issues/3"
    method, url, kwargs = session.calls[0]
    assert url == "https://api.github.com/repos/team/web/issues"
    assert kwargs["json"]["labels"] == [
        "ada-scan",
        "accessibility",
        "image-alt",
        "priority: Critical",
    ]
    assert session.headers["Authorization"] == "Bearer ghp_x"
