# GitHub Issues (also what GitHub Projects boards show); screenshot names are listed in the text
import requests

from scanner.constants import HTTP_TIMEOUT
from scanner.tickets.base import TicketSender

API_URL = "https://api.github.com"

# Issues per page when listing (GitHub's maximum is 100)
PER_PAGE = 100


class GitHubSender(TicketSender):
    name = "GitHub"
    required_settings = ["GITHUB_TOKEN", "GITHUB_REPO"]

    def __init__(self, session=None):
        super().__init__()
        # "owner/repo"
        self.repo = self.settings["GITHUB_REPO"]
        self.session = session or requests.Session()
        self.session.headers["Authorization"] = (
            f"Bearer {self.settings['GITHUB_TOKEN']}"
        )
        self.session.headers["Accept"] = "application/vnd.github+json"

    def find_open(self, draft):
        # List open issues with our labels (not Search: search sees new issues only after a delay,
        # so a quick re-run would file a duplicate), then compare titles exactly
        labels = f"ada-scan,{draft.rule_id}"
        page = 1
        while True:
            response = self.session.get(
                f"{API_URL}/repos/{self.repo}/issues",
                params={
                    "state": "open",
                    "labels": labels,
                    "per_page": PER_PAGE,
                    "page": page,
                },
                timeout=HTTP_TIMEOUT,
            )
            response.raise_for_status()
            issues = response.json()
            for issue in issues:
                # This list also has pull requests: skip them
                if "pull_request" not in issue and issue["title"] == draft.title:
                    return issue["html_url"]
            # A page that isn't full is the last one
            if len(issues) < PER_PAGE:
                return None
            page += 1

    def create(self, draft):
        # Priority goes into a label: plain issues have no priority field
        body = {
            "title": draft.title,
            "body": draft.description,
            "labels": draft.labels + [f"priority: {draft.priority}"],
        }
        response = self.session.post(
            f"{API_URL}/repos/{self.repo}/issues", json=body, timeout=HTTP_TIMEOUT
        )
        response.raise_for_status()
        return response.json()["html_url"]
