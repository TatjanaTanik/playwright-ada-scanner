# Integration test: screenshots of real violations on the W3C demo page
from playwright._impl import page

from scanner.report import *
from scanner.scan import scan

from tests.integration.w3c_pages import *


def test_screenshots_are_saved_for_violations(page, tmp_path):
    # Arrange: scan the broken W3C page
    page.goto(BAD_DEMO_PAGE)
    result = scan(page, "W3C bad demo home")

    # takes screenshot into a temp folder
    screenshots = take_screenshots(page, result.violations, tmp_path)

    # Show where the pictures were saved, so we can open the folder
    print(f"\nScreenshots saved in: {tmp_path / 'screenshots'}")

    # # TEMPORARY: save into the real reports folder so we can look at the pictures
    # screenshots = take_screenshots(page, result.violations, report_folder("W3C bad demo home"))

    # Assert: one entry per rule. at least one pic
    assert set(screenshots) == {v["id"] for v in result.violations}
    all_files = [path for paths in screenshots.values() for path in paths]
    assert len(all_files) > 0
    for path in all_files:
        assert (tmp_path / path).exists()