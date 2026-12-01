---
name: write-unit-tests
description: How to write pytest unit tests in tests/unit/ for playwright-ada-scanner (no browser, no network, no real board). Use when adding or changing unit tests, or when a new feature or bug fix needs them. Not for Gherkin/BDD scenarios in tests/bdd/ or integration tests in tests/integration/.
---

# Writing unit tests in this project

Every new feature or fix gets unit tests in `tests/unit/`. Unit tests use no browser, no network and no real board. Each test must be able to fail. If it would still pass with the feature removed, it tests nothing.

## The rules

1. **Arrange / Act / Assert comments.** Mark the three parts of each test with a comment. Add a few words after the label saying what is being set up or checked, and why.
2. **Plain-English "why" comments.** Put a short comment above any line whose reason isn't obvious: why this input, why this fake, why this value is expected. The reader is learning, so avoid jargon.
3. **No real HTTP.** A ticket sender gets `FakeSession` from `tests/unit/fake_http.py`, never a real `requests.Session`.
4. **No files in the repo.** Write to `tmp_path`. Anything that calls `report_folder()` or `scan()` needs `monkeypatch.chdir(tmp_path)`, so `reports/` is created in a temporary folder and not in the repo.
5. **No real tickets.** Remove `ADA_TICKETS` (and any board settings the test depends on) with `monkeypatch.delenv(..., raising=False)`, and never set it to `1` unless every sender is fake.
6. **Edge cases and a failure case, always.** See the checklist below.

## Shape of a test

```python
def test_board_down_does_not_stop_the_scan(tmp_path, monkeypatch, capsys):
    # Arrange: no real screenshots, and a board that can't be reached
    monkeypatch.setattr(
        tickets, "take_screenshots", lambda page, violations, folder: {}
    )

    class DownBoard:
        name = "Fake"

        def find_open(self, draft):
            raise requests.ConnectionError("board is down")

    # Act: the error must not reach the test
    filed = report_bugs(
        page=None, result=make_result(tmp_path, [CRITICAL]), board=DownBoard()
    )

    # Assert: nothing filed, and the skip is explained to the user
    assert filed == []
    assert "could not file a ticket for image-alt" in capsys.readouterr().out
```

- Name the test after the behaviour, as a sentence: `test_<what happens>_<when>`.
- Check one behaviour per test. Several asserts are fine if they describe the same outcome.
- Start each file with a one-line comment saying what it tests and that nothing real is called.

## Faking the outside world

**Board HTTP: `FakeSession` and `FakeResponse`**

`FakeSession(*responses)` answers each request with the next `FakeResponse` in order, and records each call in `session.calls` as `(method, url, kwargs)`. `FakeResponse(body, status)` raises `requests.HTTPError` from `raise_for_status()` when the status is 400 or higher.

```python
from tests.unit.fake_http import FakeResponse, FakeSession


def test_linear_creates_issue(linear_settings, draft):
    # Arrange: Linear answers with the new issue
    session = FakeSession(
        FakeResponse(
            {
                "data": {
                    "issueCreate": {
                        "success": True,
                        "issue": {
                            "identifier": "WEB-4",
                            "url": "https://linear.app/x/WEB-4",
                        },
                    }
                }
            }
        )
    )

    # Act
    url = LinearSender(session).create(draft)

    # Assert: the link comes back, and the request carried the team id
    assert url == "https://linear.app/x/WEB-4"
    assert session.calls[0][2]["json"]["variables"]["input"]["teamId"] == "team-1"
```

Queue one `FakeResponse` per request the sender makes, in order. If you queue too few, `pop(0)` raises `IndexError`, which tells you the sender made more requests than expected.

**Board settings:** set them with `monkeypatch.setenv` in a fixture (see `jira_settings` and `linear_settings` in `tests/unit/test_ticket_senders.py`). monkeypatch puts the environment back after each test. Use obviously fake values such as `"token"` or `"lin_key"`, never real ones.

**Environment dictionaries:** when a function takes an `environ` argument (like `load_settings`), pass an ordinary `{}` instead of patching `os.environ`.

**Screenshots and the browser:** in ticket tests, replace them with `monkeypatch.setattr(tickets, "take_screenshots", lambda page, violations, folder: {})` and pass `page=None`. To test screenshot code itself, use the small fake page and elements in `tests/unit/test_report.py` (`FakePage`, `FakeElement` with `fail_on=`).

**Boards in `report_bugs` tests:** a small class with `name`, `find_open(draft)` and `create(draft)` is enough, and it can be passed straight in as `board=`.

## Files and reports

```python
def test_report_folder_has_a_safe_name(tmp_path, monkeypatch):
    # Arrange: work inside a temp folder, so reports/ isn't created in the repo
    monkeypatch.chdir(tmp_path)
    ...
```

- Build a `ScanResult` with `report_path=tmp_path / "results.json"` (see `make_result` in `tests/unit/test_ticket_settings.py`).
- Read the written file back and check its contents. Don't just check that it exists.

## Edge-case and failure checklist

For every feature, go through this list and write a test for each item that applies:

- **Failure case (required):** the thing breaks. The board is down (`requests.ConnectionError`), answers 4xx/5xx (`FakeResponse(status=500)`), or sends an unexpected body (`null`, a missing field, a list instead of an object). Settings are missing or wrong (`pytest.raises(ValueError, match="...")`). The browser times out (`playwright.sync_api.TimeoutError`). The disk is full (`OSError`). Assert what the user sees: a clear message (`match=` or `capsys`), what is skipped, and what is still saved.
- **Empty input:** no violations, no nodes, empty lists, an empty string, a missing `.env` file.
- **`None`:** where a value can be missing (`report_path`, `failureSummary`, a field in an answer).
- **Boundaries:** exactly the limit and one over it (for example `MAX_SCREENSHOTS_PER_RULE`).
- **Odd text:** extra spaces, mixed case (`"azure  boards"`, `"LINEAR"`), special characters in scan names (`"Add member modal!"`).
- **Things to skip:** hidden elements, iframe selectors (a list, not a string), page-level tags, best-practice rules (which never block).
- **Partial success:** one item fails and the others still work. Results filed before a crash are still saved to `results.json`.
- **Already exists:** an open ticket is reused, not filed again.

Use `@pytest.mark.parametrize` when the same check runs for several inputs, such as board names or several error types.

## Running

```bash
pytest tests/unit                                    # after every change
pytest tests/unit/test_report.py::test_name          # one test while working on it
```

Run integration or BDD tests only when the change affects how the browser or axe is driven, or when asked. They need the network and open a browser window.
