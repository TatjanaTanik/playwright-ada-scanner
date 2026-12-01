# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An ADA / WCAG 2.2 accessibility scanner. It runs axe-core through Playwright (Python, sync API, `axe-playwright-python`), saves a JSON report for each scan, and can file one bug ticket per failing axe rule on Jira, Azure DevOps, Linear or GitHub. When ticket sending is off, it writes the tickets as local Markdown drafts instead. Scans are written as pytest tests or as Gherkin scenarios (pytest-bdd).

## Commands

```bash
source .venv/bin/activate          # Python 3.14 venv
pip install -r requirements.txt
playwright install chromium        # browsers for pytest-playwright

pytest                             # everything (tests/ is the testpath)
pytest tests/unit                  # fast, no browser or network
pytest tests/unit/test_severity.py::test_name   # a single test
pytest tests/bdd                   # Gherkin scenarios in tests/bdd/features/
```

`pytest.ini` sets `addopts = --headed --slowmo 500`, so browser tests open a visible window and run slowly. For a headless, full-speed run, clear it with `pytest -o addopts="" tests/integration`.

Integration and BDD tests use live public W3C pages (`tests/integration/w3c_pages.py`), so they need network access. The W3C "bad demo" page is broken on purpose, so tests that scan it expect violations, and the sample feature marks that scenario `@xfail`.

## Architecture

**Scan flow** (`scanner/scan.py`): `scan(page, name, modal=False, fail_on=None, include_aaa=False, include_best_practice=False)` builds a `ScanConfig` (`scanner/config.py`), runs axe limited by `runOnly` WCAG tags, and returns a `ScanResult`. It also always writes `reports/<safe name>/results.json` (`scanner/report.py`), overwriting the previous run.
- `modal=True` finds the topmost visible element matching `MODAL_SELECTOR` and temporarily adds the `data-ada-scan-target` attribute to it, so axe's context can target it. The attribute is removed in a `finally` block. If no modal is open, the scan raises `AssertionError`.
- `ScanResult.blocking` = violations whose impact is in `fail_on` **and** that are not `best-practice` (best-practice never blocks). `warnings` is everything else. Tests assert on `blocking`.

**Severity vocabulary**: axe impacts (`critical/serious/moderate/minor`) map to the team's names (`Critical/High/Medium/Low`) through `SEVERITY_BY_IMPACT`. `scanner/severity.py:parse_severities` turns Gherkin text such as `"Critical, High"` or `"all"` into axe impacts.

**Tickets** (`scanner/tickets/`): `report_bugs(page, result, board)` in `__init__.py` is the entry point.
- `board_key()` turns user-facing board names ("Azure DevOps", "GitHub Issues", …) into keys in `SENDERS`. To add a board, write one `TicketSender` subclass and add one line to `SENDERS` and `BOARD_NAMES`.
- Real tickets are sent only when `ADA_TICKETS=1`. Otherwise every board is replaced by `FileSender`, which writes Markdown drafts to `reports/<scan>/tickets/`. Settings come from env vars or `.env` (`load_settings` at import time; see `.env.example`), except `ADA_TICKETS`, which is ignored in `.env` so it must be set for the run itself. A failed screenshot is skipped (`SCREENSHOT_ERRORS` in `report.py`) and never stops ticket filing.
- `TicketSender.__init__` (`base.py`) checks `required_settings` and fails fast. Each sender implements `find_open(draft)` (dedupe by exact title `[ADA] <rule-id>: <scan name>`) and `create(draft)`.
- `draft.py:build_drafts` turns blocking violations plus screenshots (`report.take_screenshots`, red outline, at most `MAX_SCREENSHOTS_PER_RULE` per rule) into `TicketDraft`s. For each draft, `report_bugs` catches `TICKET_ERRORS` (board down, an unexpected answer, an unreadable screenshot) and skips only that ticket, and it always saves the tickets filed so far to `results.json` in a `finally` block, because board failures must not hide the scan result.
- The Gherkin "tracks bugs in" step calls `get_sender()` up front, so a typo or a missing token fails before the scan. `report_bugs` accepts either a board name or a sender that's already built.
- Senders accept an injected `session`. Unit tests pass `tests/unit/fake_http.py:FakeSession`, which records calls and returns queued `FakeResponse`s, so no real HTTP is made.

**Gherkin** (`tests/bdd/`): `test_features.py` calls `scenarios("features")`, so every `.feature` file is picked up automatically. All step definitions live in `tests/bdd/conftest.py`, and a `scenario_data` dict passes the board and result between steps. The available steps are documented in `README.md`.

**Constants**: every fixed value (WCAG tags, impacts, selectors, report dir, ticket limits and labels, HTTP timeout) lives in `scanner/constants.py`. Modules use `from scanner.constants import *`.

## Conventions

- Comments are short plain-English notes above almost every step, explaining *why*. Keep this style in new code.
- Tests follow Arrange / Act / Assert comments. Integration tests that write reports `monkeypatch.chdir(tmp_path)` so `reports/` stays out of the repo, and they unset `ADA_TICKETS` so no real tickets are filed.
- `reports/`, `.env`, `.idea/` and `test-results/` are git-ignored.

## Working with me

- I'm learning. Explain every command you run and every change you make at a beginner level: what it does and why.
- Never commit `.env` or any tokens, keys or other secrets. Before every commit, check what is staged.
- Never set `ADA_TICKETS=1` or send real tickets to any board unless I ask in the current session. Run tests without it, so tickets are only written as local Markdown drafts.
- Work on feature branches. Never commit to `main`.
- Write unit tests for every new feature, edge cases included.
- After a change, run `pytest tests/unit`. Run the integration or BDD tests only when the change needs them (for example, a change to how the browser or axe is driven) or when I ask.
- Ask before any big refactor.
