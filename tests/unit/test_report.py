# Unit test for report.py: real files, but in a temp folder pytest cleans up
import json

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from scanner.config import ScanConfig
from scanner.report import *
from scanner.scan import ScanResult


def test_report_folder_has_a_safe_name(tmp_path, monkeypatch):
    # Arrange: work inside temp folder
    monkeypatch.chdir(tmp_path)

    # make a folder with spaces and a symbol
    folder = report_folder("Add member modal!")

    # Assert: the name is cleaned up and the folder exists
    assert folder.name == "Add_member_modal"
    assert folder.is_dir()


def test_save_json_writes_the_results(tmp_path):
    # Arrange: a result with one critical violation and one item to check by hand
    violation = {
        "id": "image-alt",
        "impact": "critical",
        "tags": ["wcag2a"],
        "nodes": [{}],
    }
    needs_review = {
        "id": "color-contrast",
        "impact": "serious",
        "tags": ["wcag2aa"],
        "nodes": [{}],
    }
    result = ScanResult(
        name="Home",
        url="https://example.com",
        target="page",
        config=ScanConfig(),
        violations=[violation],
        incomplete=[needs_review],
    )

    # Act: save it into the temporary folder
    path = save_json(result, tmp_path)

    # Assert: read the file back; the data is there and the scan failed
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["name"] == "Home"
    assert data["passed"] is False
    assert data["blocking"][0]["id"] == "image-alt"
    assert data["incomplete"][0]["id"] == "color-contrast"


# ---------- Screenshots (fake page: no browser) ----------


class FakeElement:
    # Stands in for a Playwright locator; fail_on names the step that breaks
    def __init__(self, tag="img", visible=True, fail_on=None):
        self.tag = tag
        self.visible = visible
        self.fail_on = fail_on
        self.outline = ""

    def is_visible(self):
        return self.visible

    def evaluate(self, script, arg=None):
        if self.fail_on == "evaluate":
            # What Playwright raises when an element vanished while it waited
            raise PlaywrightTimeoutError("Timeout 30000ms exceeded")
        if "tagName" in script:
            return self.tag
        if "4px solid red" in script:
            self.outline = "4px solid red"
            return None
        if "= value" in script:
            self.outline = arg
            return None
        return self.outline

    def scroll_into_view_if_needed(self):
        if self.fail_on == "scroll":
            raise PlaywrightError("Element is not attached to the DOM")


class FakeLocator:
    def __init__(self, element):
        self.first = element


class FakePage:
    def __init__(self, elements, save_fails=False):
        self.elements = elements
        self.save_fails = save_fails
        self.saved = []

    def locator(self, selector):
        return FakeLocator(self.elements[selector])

    def screenshot(self, path):
        if self.save_fails:
            raise OSError("No space left on device")
        self.saved.append(path)


def violation_on(*selectors):
    return {
        "id": "image-alt",
        "nodes": [{"target": [selector]} for selector in selectors],
    }


def test_screenshots_of_visible_elements(tmp_path):
    # Arrange: one normal element, one hidden, one inside an iframe (a list, not CSS)
    page = FakePage({"#logo": FakeElement(), "#hidden": FakeElement(visible=False)})
    violation = {
        "id": "image-alt",
        "nodes": [
            {"target": ["#logo"]},
            {"target": ["#hidden"]},
            {"target": [["iframe", "#inside"]]},
        ],
    }

    # Act
    screenshots = take_screenshots(page, [violation], tmp_path)

    # Assert: only the visible one is photographed
    assert screenshots == {"image-alt": ["screenshots/image-alt_1.png"]}
    assert page.saved == [tmp_path / "screenshots" / "image-alt_1.png"]


def test_vanished_element_skips_only_its_screenshot(tmp_path, capsys):
    # Arrange: the first element disappears while Playwright waits for it (timeout)
    page = FakePage({"#gone": FakeElement(fail_on="evaluate"), "#logo": FakeElement()})

    # Act: no error reaches the caller
    screenshots = take_screenshots(page, [violation_on("#gone", "#logo")], tmp_path)

    # Assert: the second picture is still taken, and the skip is explained
    assert screenshots == {"image-alt": ["screenshots/image-alt_2.png"]}
    assert "No screenshot for image-alt element 1" in capsys.readouterr().out


def test_failed_scroll_skips_the_picture_and_removes_the_red_outline(tmp_path):
    # Arrange: the element is detached from the page after the outline is added
    detached = FakeElement(fail_on="scroll")
    page = FakePage({"#detached": detached})

    # Act
    screenshots = take_screenshots(page, [violation_on("#detached")], tmp_path)

    # Assert: no picture, and the page's own outline (none) is put back
    assert screenshots == {"image-alt": []}
    assert detached.outline == ""


def test_picture_that_cannot_be_saved_is_skipped(tmp_path, capsys):
    # Arrange: the disk is full, so every save fails
    page = FakePage({"#logo": FakeElement()}, save_fails=True)

    # Act
    screenshots = take_screenshots(page, [violation_on("#logo")], tmp_path)

    # Assert
    assert screenshots == {"image-alt": []}
    assert "No space left on device" in capsys.readouterr().out
