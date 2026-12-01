# playwright-ada-scanner
ADA / WCAG 2.2 accessibility scanner built with Playwright, Python and axe-core (work in progress)

## Writing accessibility tests in Gherkin

Feature files go in `tests/bdd/features/`. Every `.feature` file there runs automatically.

```gherkin
Feature: Checkout accessibility

  Background:
    Given the team tracks bugs in "Jira"

  Scenario: Checkout page has no serious problems
    Given I open "https://shop.example.com/checkout"
    When I scan the page "Checkout" failing on "critical, serious"
    Then the page has no blocking accessibility violations

  Scenario: Address modal
    Given I open "https://shop.example.com/checkout"
    And I click the "Add address" button
    When I scan the open modal "Address modal" failing on "all"
    Then the page has no blocking accessibility violations
```

- **Severities** (`failing on "..."`): `critical`, `serious`, `moderate`, `minor`, or `Critical`, `High`, `Medium`, `Low`, comma-separated, or `all`. Only these fail the test and get tickets.
- **Board** (`tracks bugs in "..."`): `Jira`, `Azure DevOps`, `Linear`, `GitHub` or `File`.

## Bug tickets

When a scan finds blocking violations, it files **one ticket per rule**, for example `[ADA] image-alt: Checkout`, with the failing elements, how to fix them, and screenshots. If an open ticket with the same title already exists, it's reused and not filed twice.

- **By default (local runs):** tickets are written as Markdown drafts in `reports/<scan name>/tickets/`, and nothing is sent.
- **Real tickets:** put the board's settings in `.env` (copy `.env.example` and fill in the board your team uses), then turn tickets on for one run: `ADA_TICKETS=1 pytest tests/bdd`, or set `ADA_TICKETS=1` as a CI variable. `ADA_TICKETS` in `.env` is ignored on purpose, so real tickets are never left switched on by accident.

Every scan also saves `reports/<scan name>/results.json`, with all violations, items to check by hand, and the filed tickets.
