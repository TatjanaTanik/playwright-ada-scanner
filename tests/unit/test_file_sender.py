# Unit tests for FileSender: Markdown drafts in reports/<scan>/tickets
from scanner.tickets.draft import TicketDraft
from scanner.tickets.file_sender import FileSender


def make_draft():
    return TicketDraft(
        scan_name="Home page",
        rule_id="image-alt",
        title="[ADA] image-alt: Home page",
        description="Images need alt text",
        priority="Critical",
        labels=["ada-scan", "accessibility", "image-alt"],
    )


def test_writes_markdown_then_finds_it_as_open(tmp_path, monkeypatch):
    # Arrange: reports/ goes into the temp folder
    monkeypatch.chdir(tmp_path)
    sender = FileSender()
    draft = make_draft()

    # Nothing filed yet
    assert sender.find_open(draft) is None

    # Act
    path = sender.create(draft)

    # Assert: the file is there, has the ticket text, and now counts as open
    assert path.endswith("reports/Home_page/tickets/image-alt.md")
    text = (tmp_path / path).read_text(encoding="utf-8")
    assert "# [ADA] image-alt: Home page" in text
    assert "**Priority:** Critical" in text
    assert "Images need alt text" in text
    assert sender.find_open(draft) == path
