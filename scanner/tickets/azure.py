# Azure DevOps Boards: Bug work items, with screenshots attached
import html

import requests

from scanner.constants import HTTP_TIMEOUT
from scanner.tickets.base import TicketSender

API_VERSION = "7.1"

# Our severity -> Azure's Priority field (1 is highest)
AZURE_PRIORITY = {"Critical": 1, "High": 2, "Medium": 3, "Low": 4}

# States that mean the bug is finished
CLOSED_STATES = "'Closed', 'Done', 'Removed', 'Resolved'"


class AzureSender(TicketSender):
    name = "Azure DevOps"
    required_settings = ["AZURE_ORG", "AZURE_PROJECT", "AZURE_PAT"]

    def __init__(self, session=None):
        super().__init__()
        self.base_url = f"https://dev.azure.com/{self.settings['AZURE_ORG']}/{self.settings['AZURE_PROJECT']}"
        self.session = session or requests.Session()
        # Personal access token with "Work Items: Read & write"; the user name stays empty
        self.session.auth = ("", self.settings["AZURE_PAT"])

    def link(self, work_item_id):
        return f"{self.base_url}/_workitems/edit/{work_item_id}"

    def find_open(self, draft):
        # WIQL: Azure's query language; ' inside the title is written as ''
        title = draft.title.replace("'", "''")
        query = (
            "SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project "
            f"AND [System.WorkItemType] = 'Bug' AND [System.Title] = '{title}' "
            f"AND [System.State] NOT IN ({CLOSED_STATES})"
        )
        response = self.session.post(
            f"{self.base_url}/_apis/wit/wiql",
            params={"api-version": API_VERSION},
            json={"query": query},
            timeout=HTTP_TIMEOUT,
        )
        response.raise_for_status()
        items = response.json().get("workItems", [])
        return self.link(items[0]["id"]) if items else None

    def upload(self, path):
        # Upload one screenshot; Azure gives back a URL to link to the bug
        with open(path, "rb") as file:
            response = self.session.post(
                f"{self.base_url}/_apis/wit/attachments",
                params={"fileName": path.name, "api-version": API_VERSION},
                headers={"Content-Type": "application/octet-stream"},
                data=file,
                timeout=HTTP_TIMEOUT,
            )
        response.raise_for_status()
        return response.json()["url"]

    def create(self, draft):
        # Bugs show "Repro Steps" (HTML), so the Markdown goes in as preformatted text
        steps = f"<pre>{html.escape(draft.description)}</pre>"
        operations = [
            {"op": "add", "path": "/fields/System.Title", "value": draft.title},
            {
                "op": "add",
                "path": "/fields/Microsoft.VSTS.TCM.ReproSteps",
                "value": steps,
            },
            {
                "op": "add",
                "path": "/fields/Microsoft.VSTS.Common.Priority",
                "value": AZURE_PRIORITY[draft.priority],
            },
            {
                "op": "add",
                "path": "/fields/System.Tags",
                "value": "; ".join(draft.labels),
            },
        ]
        for path in draft.screenshots:
            operations.append(
                {
                    "op": "add",
                    "path": "/relations/-",
                    "value": {"rel": "AttachedFile", "url": self.upload(path)},
                }
            )

        response = self.session.post(
            f"{self.base_url}/_apis/wit/workitems/$Bug",
            params={"api-version": API_VERSION},
            headers={"Content-Type": "application/json-patch+json"},
            json=operations,
            timeout=HTTP_TIMEOUT,
        )
        response.raise_for_status()
        return self.link(response.json()["id"])
