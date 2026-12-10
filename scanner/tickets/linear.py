# Linear: issues through its GraphQL API (screenshot names are listed in the text)
import requests

from scanner.constants import HTTP_TIMEOUT
from scanner.tickets.base import TicketSender

API_URL = "https://api.linear.app/graphql"

# Our severity -> Linear priority (1 urgent ... 4 low)
LINEAR_PRIORITY = {"Critical": 1, "High": 2, "Medium": 3, "Low": 4}

FIND_QUERY = """
query($team: ID!, $title: String!) {
  issues(filter: {team: {id: {eq: $team}}, title: {eq: $title},
                  state: {type: {nin: ["completed", "canceled"]}}}) {
    nodes { identifier url }
  }
}
"""

CREATE_MUTATION = """
mutation($input: IssueCreateInput!) {
  issueCreate(input: $input) { success issue { identifier url } }
}
"""


class LinearSender(TicketSender):
    name = "Linear"
    required_settings = ["LINEAR_API_KEY", "LINEAR_TEAM_ID"]

    def __init__(self, session=None):
        super().__init__()
        self.team_id = self.settings["LINEAR_TEAM_ID"]
        self.session = session or requests.Session()
        # Personal API key goes in as-is (no "Bearer")
        self.session.headers["Authorization"] = self.settings["LINEAR_API_KEY"]

    def call(self, query, variables):
        # GraphQL answers 200 even on errors, so check "errors" too
        response = self.session.post(
            API_URL, json={"query": query, "variables": variables}, timeout=HTTP_TIMEOUT
        )
        response.raise_for_status()
        body = response.json()
        if body.get("errors"):
            raise requests.HTTPError(f"Linear: {body['errors'][0].get('message')}")
        return body["data"]

    def find_open(self, draft):
        nodes = self.call(FIND_QUERY, {"team": self.team_id, "title": draft.title})[
            "issues"
        ]["nodes"]
        return nodes[0]["url"] if nodes else None

    def create(self, draft):
        issue_input = {
            "teamId": self.team_id,
            "title": draft.title,
            "description": draft.description,
            "priority": LINEAR_PRIORITY[draft.priority],
        }
        data = self.call(CREATE_MUTATION, {"input": issue_input})["issueCreate"]
        # Linear can answer success: false with no issue: say so clearly
        if not data.get("success") or not data.get("issue"):
            raise requests.HTTPError(
                f"Linear: the issue for {draft.rule_id} was not created"
            )
        return data["issue"]["url"]
