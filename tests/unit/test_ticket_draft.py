# Unit tests for build_drafts: the ticket text, the same for every board
from scanner.config import ScanConfig
from scanner.constants import MAX_ELEMENTS_PER_TICKET
from scanner.scan import ScanResult
from scanner.tickets.draft import build_drafts


def make_violation(rule_id, impact, tags, element_count=1):
    nodes = [
        {"target": [f"#el{n}"], "failureSummary": "Fix this"}
        for n in range(element_count)
    ]
    return {
        "id": rule_id,
        "impact": impact,
        "tags": tags,
        "help": f"{rule_id} help",
        "helpUrl": f"https://help/{rule_id}",
        "nodes": nodes,
    }


def make_result(tmp_path, violations):
    return ScanResult(
        name="Home",
        url="https://example.com",
        target="page",
        config=ScanConfig(),
        violations=violations,
        report_path=tmp_path / "results.json",
    )


def test_one_draft_per_blocking_rule_and_none_for_warnings(tmp_path):
    # Arrange: two blocking rules, one minor (warning) and one best-practice (warning)
    result = make_result(
        tmp_path,
        [
            make_violation("image-alt", "critical", ["wcag2a"]),
            make_violation("label", "serious", ["wcag2a"]),
            make_violation("minor-rule", "minor", ["wcag2aa"]),
            make_violation("region", "moderate", ["best-practice"]),
        ],
    )

    drafts = build_drafts(result)

    assert [d.rule_id for d in drafts] == ["image-alt", "label"]


def test_title_priority_and_labels(tmp_path):
    result = make_result(tmp_path, [make_violation("label", "serious", ["wcag2a"])])

    draft = build_drafts(result)[0]

    # Same title every run: that's how an open ticket is found again
    assert draft.title == "[ADA] label: Home"
    assert draft.priority == "High"
    assert draft.labels == ["ada-scan", "accessibility", "label"]
    assert "https://example.com" in draft.description
    assert "https://help/label" in draft.description


def test_long_element_list_is_cut(tmp_path):
    count = MAX_ELEMENTS_PER_TICKET + 5
    result = make_result(
        tmp_path,
        [make_violation("image-alt", "critical", ["wcag2a"], element_count=count)],
    )

    description = build_drafts(result)[0].description

    assert f"Failing elements ({count})" in description
    assert f"#el{MAX_ELEMENTS_PER_TICKET - 1}" in description
    assert f"#el{MAX_ELEMENTS_PER_TICKET}`" not in description
    assert "...and 5 more." in description


def test_screenshots_become_full_paths(tmp_path):
    result = make_result(
        tmp_path, [make_violation("image-alt", "critical", ["wcag2a"])]
    )

    draft = build_drafts(result, {"image-alt": ["screenshots/image-alt_1.png"]})[0]

    assert draft.screenshots == [tmp_path / "screenshots" / "image-alt_1.png"]
    assert "image-alt_1.png" in draft.description
