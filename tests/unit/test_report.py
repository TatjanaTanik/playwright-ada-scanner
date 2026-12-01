# Unit test for report.py: real files, but in a temp folder pytest cleans up
import json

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
