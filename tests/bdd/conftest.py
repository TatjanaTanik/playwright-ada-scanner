# Gherkin steps every .feature file in tests/bdd/features can use
import pytest
from pytest_bdd import given, parsers, then, when

from scanner.scan import scan
from scanner.severity import parse_severities
from scanner.tickets import get_sender, report_bugs


@pytest.fixture
def scenario_data():
    # Shared notes between the steps of one scenario (board sender, scan result)
    return {}


@given(parsers.parse('the team tracks bugs in "{board}"'))
def team_board(scenario_data, board):
    # Make the sender right away: a typo in the name or a missing token fails here,
    # before the scan, and even on pages that turn out to have no violations
    scenario_data["board"] = get_sender(board)


@given(parsers.parse('I open "{url}"'))
def open_page(page, url):
    page.goto(url)


@given(parsers.parse('I click the "{name}" button'))
def click_button(page, name):
    page.get_by_role("button", name=name).click()


def scan_and_report(page, scenario_data, name, severities, modal):
    # Scan, then file tickets for what blocks (if the Background named a board)
    result = scan(page, name, modal=modal, fail_on=parse_severities(severities))
    if "board" in scenario_data:
        report_bugs(page, result, scenario_data["board"])
    scenario_data["result"] = result


@when(parsers.parse('I scan the page "{name}" failing on "{severities}"'))
def scan_page(page, scenario_data, name, severities):
    scan_and_report(page, scenario_data, name, severities, modal=False)


@when(parsers.parse('I scan the open modal "{name}" failing on "{severities}"'))
def scan_modal(page, scenario_data, name, severities):
    scan_and_report(page, scenario_data, name, severities, modal=True)


@then("the page has no blocking accessibility violations")
def no_blocking(scenario_data):
    result = scenario_data["result"]
    if not result.blocking:
        return
    # Readable failure: each rule, how many elements, and its ticket
    ticket_by_rule = {t["rule"]: t["ticket"] for t in result.tickets}
    lines = [f"{result.name}: {len(result.blocking)} blocking rule(s) on {result.url}"]
    for violation in result.blocking:
        ticket = ticket_by_rule.get(violation["id"], "no ticket")
        lines.append(
            f"  - {violation['id']} ({violation['impact']}, "
            f"{len(violation['nodes'])} element(s)): {ticket}"
        )
    lines.append(f"Full results: {result.report_path}")
    pytest.fail("\n".join(lines))
