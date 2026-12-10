# Jira Cloud: Bug issues through the REST API, with screenshots attached
import requests

from scanner.constants import HTTP_TIMEOUT
from scanner.tickets.base import TicketSender

# Our severity -> Jira's default priority names
JIRA_PRIORITY = {
    "Critical": "Highest",
    "High": "High",
    "Medium": "Medium",
    "Low": "Low",
}


class JiraSender(TicketSender):
    name = "Jira"
    required_settings = ["JIRA_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT"]

    def __init__(self, session=None):
        super().__init__()
        self.base_url = self.settings["JIRA_URL"].rstrip("/")
        self.project = self.settings["JIRA_PROJECT"]
        self.session = session or requests.Session()
        # Jira Cloud: your email + an API token
        self.session.auth = (
            self.settings["JIRA_EMAIL"],
            self.settings["JIRA_API_TOKEN"],
        )

    def link(self, key):
        return f"{self.base_url}/browse/{key}"

    def find_open(self, draft):
        # Search by labels (exact), then compare titles ourselves: Jira's text search is fuzzy
        jql = (
            f'project = "{self.project}" AND labels = "ada-scan" AND labels = "{draft.rule_id}" '
            f"AND statusCategory != Done"
        )
        response = self.session.get(
            f"{self.base_url}/rest/api/3/search/jql",
            params={"jql": jql, "fields": "summary"},
            timeout=HTTP_TIMEOUT,
        )
        response.raise_for_status()
        for issue in response.json().get("issues", []):
            if issue["fields"]["summary"] == draft.title:
                return self.link(issue["key"])
        return None

    def create(self, draft):
        fields = {
            "project": {"key": self.project},
            "issuetype": {"name": "Bug"},
            "summary": draft.title,
            "description": draft.description,
            "labels": draft.labels,
            "priority": {"name": JIRA_PRIORITY[draft.priority]},
        }
        response = self.session.post(
            f"{self.base_url}/rest/api/2/issue",
            json={"fields": fields},
            timeout=HTTP_TIMEOUT,
        )
        response.raise_for_status()
        key = response.json()["key"]

        # Attach the screenshots (Jira wants this header on uploads)
        for path in draft.screenshots:
            try:
                with open(path, "rb") as file:
                    upload = self.session.post(
                        f"{self.base_url}/rest/api/2/issue/{key}/attachments",
                        headers={"X-Atlassian-Token": "no-check"},
                        files={"file": (path.name, file, "image/png")},
                        timeout=HTTP_TIMEOUT,
                    )
                upload.raise_for_status()
            except (requests.RequestException, OSError) as error:
                # The issue already exists: a lost screenshot must not lose the ticket link
                print(
                    f"\nJira: {key} was created, but {path.name} could not be attached: {error!r}"
                )
        return self.link(key)
