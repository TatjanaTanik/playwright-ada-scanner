Feature: Accessibility of the W3C demo pages

  Background:
    Given the team tracks bugs in "Jira"

  # The W3C demo page is broken on purpose, so this scenario is expected to fail
  # and shows the tickets it files. Remove @xfail on your own pages.
  @xfail
  Scenario: Home page has no critical problems
    Given I open "https://www.w3.org/WAI/demos/bad/before/home.html"
    When I scan the page "W3C bad demo home" failing on "critical"
    Then the page has no blocking accessibility violations

  Scenario: Add address modal meets our standard
    Given I open "https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/examples/dialog/"
    And I click the "Add Delivery Address" button
    When I scan the open modal "Add address modal" failing on "critical, serious, moderate"
    Then the page has no blocking accessibility violations
