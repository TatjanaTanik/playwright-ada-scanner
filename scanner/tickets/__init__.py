# Files bug tickets for blocking violations on the team's board
import os

import requests
from dotenv import load_dotenv

from scanner.report import save_json, take_screenshots
from scanner.tickets.azure import AzureSender
from scanner.tickets.draft import build_drafts
from scanner.tickets.file_sender import FileSender
from scanner.tickets.github import GitHubSender
from scanner.tickets.jira import JiraSender
from scanner.tickets.linear import LinearSender

# Read settings from .env (if there is one); real env vars win
load_dotenv()

# One sender per board; a new board = one new class + one line here
SENDERS = {
    "file": FileSender,
    "jira": JiraSender,
    "azure": AzureSender,
    "linear": LinearSender,
    "github": GitHubSender,
}

# Names a feature file may use for each board (lower case, single spaces)
BOARD_NAMES = {
    "file": "file",
    "jira": "jira",
    "azure": "azure",
    "azure devops": "azure",
    "azure boards": "azure",
    "linear": "linear",
    "github": "github",
    "github issues": "github",
    "github projects": "github",
}


def board_key(board):
    # "Azure DevOps" -> "azure"; unknown names stop with a clear message
    key = BOARD_NAMES.get(" ".join(board.lower().split()))
    if key is None:
        raise ValueError(
            f"Unknown board '{board}'. Use one of: Jira, Azure DevOps, Linear, GitHub, File"
        )
    return key


def tickets_enabled():
    # Real tickets only when ADA_TICKETS=1; otherwise local drafts
    return os.environ.get("ADA_TICKETS") == "1"


def get_sender(board):
    # Check the name even in a dry run, so a typo shows up locally, not in CI
    key = board_key(board)
    if not tickets_enabled():
        key = "file"
    return SENDERS[key]()


# Errors one ticket can hit: board down or refusing (RequestException), an answer
# without the fields we expect (KeyError, TypeError, ValueError), a screenshot
# that can't be read (OSError). None of them may hide the accessibility result.
TICKET_ERRORS = (requests.RequestException, KeyError, TypeError, ValueError, OSError)


def report_bugs(page, result, board):
    # One ticket per blocking rule; open ones are reused, not filed again
    # board: a board name ("Jira"), or a sender already made by get_sender()
    if not result.blocking:
        return []
    # Settings are checked first: a missing token should stop the run
    sender = get_sender(board) if isinstance(board, str) else board
    folder = result.report_path.parent

    tickets = []
    try:
        # Screenshots of the failing elements, to attach to the tickets
        screenshots = take_screenshots(page, result.blocking, folder)

        for draft in build_drafts(result, screenshots):
            try:
                existing = sender.find_open(draft)
                if existing:
                    tickets.append(
                        {"rule": draft.rule_id, "ticket": existing, "new": False}
                    )
                    continue
                tickets.append(
                    {"rule": draft.rule_id, "ticket": sender.create(draft), "new": True}
                )
            except TICKET_ERRORS as error:
                # Skip this rule's ticket and go on with the next one
                print(
                    f"\n{sender.name}: could not file a ticket for {draft.rule_id}: {error!r}"
                )
    finally:
        # Even if something above crashed, save the tickets filed so far into results.json
        result.tickets = tickets
        save_json(result, folder)
    return tickets
