# Saves each scan as a JSON file and screenshots
import json
import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from scanner.constants import *

# Errors a screenshot can hit: the browser can't reach the element (Playwright's
# Error, which includes its TimeoutError), or the picture can't be saved (OSError)
SCREENSHOT_ERRORS = (PlaywrightError, OSError)


def report_folder(name):
    # Scan name as a folder name
    safe_name = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")

    folder = Path(REPORTS_DIR) / safe_name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def save_json(result, folder):
    # data needed for the report
    data = {
        "name": result.name,
        "url": result.url,
        "target": result.target,
        "scanned_at": datetime.now().isoformat(timespec="seconds"),
        "checked": result.config.scope_label(),
        "fail_on": result.config.fail_on,
        "passed": not result.blocking,
        "blocking": result.blocking,
        "warnings": result.warnings,
        # Needs a manual check: axe couldn't tell pass or fail
        "incomplete": result.incomplete,
        # Bug tickets filed for this scan (empty when none were filed)
        "tickets": result.tickets,
    }
    # write JSON text into results.json
    path = folder / "results.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def screenshot_element(page, node, path):
    # Photographs one failing element with a red outline; False when it can't be shown
    # axe gives the element's CSS selector as the first item of "target"
    selector = node["target"][0]
    # if elements inside iframes come as a list , not plain CSS - skip them
    if not isinstance(selector, str):
        return False

    element = page.locator(selector).first
    # Hidden elements can't be photographed - skip them
    if not element.is_visible():
        return False

    # Page-level tags (<html>, <body>, ...) re the whole page and red outline shows nothing useful
    tag_name = element.evaluate("element => element.tagName.toLowerCase()")
    if tag_name in PAGE_LEVEL_TAGS:
        return False

    original_outline = element.evaluate("element => element.style.outline")
    element.evaluate("element => element.style.outline = '4px solid red'")
    try:
        # Scroll to the element and screenshot what's on screen
        element.scroll_into_view_if_needed()
        page.screenshot(path=path)
    finally:
        # returning outline back
        element.evaluate(
            "(element, value) => element.style.outline = value", original_outline
        )
    return True


def take_screenshots(page, violations, folder):
    # Pictures go into <scan_folder>/screenshots
    screenshot_dir = folder / "screenshots"
    screenshot_dir.mkdir(exist_ok=True)

    screenshots = {}
    for violation in violations:
        rule_id = violation["id"]
        screenshots[rule_id] = []

        # Only the first few failing elements of each rule
        for number, node in enumerate(
            violation["nodes"][:MAX_SCREENSHOTS_PER_RULE], start=1
        ):
            file_name = f"{rule_id}_{number}.png"
            try:
                taken = screenshot_element(page, node, screenshot_dir / file_name)
            except SCREENSHOT_ERRORS as error:
                # The element changed or vanished: lose this one picture, not the tickets
                print(f"\nNo screenshot for {rule_id} element {number}: {error!r}")
                continue
            if taken:
                screenshots[rule_id].append(f"screenshots/{file_name}")

    return screenshots
