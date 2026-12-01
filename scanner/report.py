# Saves each scan as a JSON file and screenshots
import json
import re
from datetime import datetime
from pathlib import Path

from scanner.constants import *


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


def take_screenshots(page, violations, folder):
    # Pictures go into <scan_folder>/screenshots
    screenshot_dir = folder / "screenshots"
    screenshot_dir.mkdir(exist_ok=True)

    # Putting the red outline on the screenshot
    screenshots = {}
    for violation in violations:
        rule_id = violation["id"]
        screenshots[rule_id] = []

        # Only the first few failing elements of each rule
        for number, node in enumerate(
            violation["nodes"][:MAX_SCREENSHOTS_PER_RULE], start=1
        ):
            # axe gives the element's CSS selector as the first item of "target"
            selector = node["target"][0]
            # if elements inside iframes come as a list , not plain CSS - skip them
            if not isinstance(selector, str):
                continue

            element = page.locator(selector).first
            # Hidden elements can't be photographed - skip them
            if not element.is_visible():
                continue

            # Page-level tags (<html>, <body>, ...) re the whole page and red outline shows nothing useful
            tag_name = element.evaluate("element => element.tagName.toLowerCase()")
            if tag_name in PAGE_LEVEL_TAGS:
                continue

            original_outline = element.evaluate("element => element.style.outline")
            element.evaluate("element => element.style.outline = '4px solid red'")
            try:
                # Scroll to the element and screenshot what's on screen
                element.scroll_into_view_if_needed()
                file_name = f"{rule_id}_{number}.png"
                page.screenshot(path=screenshot_dir / file_name)
                screenshots[rule_id].append(f"screenshots/{file_name}")

            finally:
                # returning outline back
                element.evaluate(
                    "(element, value) => element.style.outline = value",
                    original_outline,
                )

    return screenshots
